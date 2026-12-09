#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TraceFig-Forge v1.0.0 CLI orchestrator: ingest, build, undo, inspect-svg, help, preflight.
Pure Python 3.8+ stdlib; coordinates tf_ingest, tf_forge, tf_chart, tf_edit, tf_out."""

import argparse
import ast
import copy
import json
import os
import re
import shutil
import sys
import time
import zipfile

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import tf_ingest
import tf_forge
import tf_chart
import tf_edit
import tf_out

VERSION = tf_ingest.VERSION


def _safe_stem(name, default="figure"):
    s = str(name or "").strip()
    if s.lower().endswith(".svg"):
        s = s[:-4]
    s = os.path.basename(s.replace("\\", "/"))
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-.")
    return s[:80] or default


def _draft_stem(filename, suffix):
    base = os.path.basename(filename)
    if base.lower().endswith(suffix.lower()):
        base = base[:-len(suffix)]
    return _safe_stem(base)


def _load_units(paths):
    if os.path.isfile(paths.units_json):
        try:
            u = tf_ingest.Units.load(paths.units_json)
            if u and (u.files or u.units or u.case_id):
                return u
        except Exception:
            pass
    u, _ = tf_ingest.index_input(paths)
    return u


def _resolve_input_file(rel_or_path, input_dir, candidates=()):
    raw = str(rel_or_path or "").strip()
    if raw:
        if os.path.isfile(raw):
            return raw
        p1 = os.path.join(input_dir, raw)
        if os.path.isfile(p1):
            return p1
        p2 = os.path.join(input_dir, "artifacts", raw)
        if os.path.isfile(p2):
            return p2
        bn = os.path.basename(raw.replace("\\", "/")).lower()
        for c in candidates:
            if os.path.basename(c.replace("\\", "/")).lower() == bn:
                cp = os.path.join(input_dir, c)
                if os.path.isfile(cp):
                    return cp
    if len(candidates) == 1:
        cp = os.path.join(input_dir, candidates[0])
        if os.path.isfile(cp):
            return cp
    return None


class _EditUnitsProxy(object):
    """Expose Units.units as .items so tf_edit B04 check always sees corpus numbers."""
    def __init__(self, u):
        self.items = list(getattr(u, "units", ()) or ()) if u is not None else []
        self.units = self.items


def _normalize_edit_ops(ops_list):
    """Accept BOTH concise SKILL.md op keys (op/id/match/new/occurrence/style/parent)
    and canonical tf_edit keys (do/target/old/text/nth/prop/value/into)."""
    out = []
    idx = 0
    for raw in (ops_list or ()):
        if not isinstance(raw, dict):
            continue
        o = dict(raw)
        do = str(o.get("do") or o.get("op") or "").strip().lower()
        if not do:
            continue
        o["do"] = do
        if not o.get("target") and o.get("id") and do not in ("insert", "insert_before", "add_elem"):
            o["target"] = o["id"]
        if o.get("occurrence") is not None and o.get("nth") is None:
            o["nth"] = o["occurrence"]
        if o.get("parent") and not o.get("into"):
            o["into"] = o["parent"]

        if do == "set_text":
            if o.get("match") and not o.get("target") and not o.get("old"):
                o["old"] = o["match"]
            if o.get("new") is not None and o.get("text") is None and o.get("value") is None:
                o["text"] = o["new"]
            if o.get("old") and not o.get("target"):
                o["target"] = "text:" + str(o["old"])

        if do == "set_style" and isinstance(o.get("style"), dict):
            for prop, val in o["style"].items():
                idx += 1
                sub = {k: v for k, v in o.items() if k not in ("style", "op", "id")}
                sub["id"] = f"OP{idx}"
                sub["do"] = "set_style"
                sub["prop"] = str(prop)
                sub["value"] = str(val)
                out.append(sub)
            continue

        if do == "set_attr" and isinstance(o.get("attrs"), dict):
            for attr, val in o["attrs"].items():
                idx += 1
                sub = {k: v for k, v in o.items() if k not in ("attrs", "op", "id")}
                sub["id"] = f"OP{idx}"
                sub["do"] = "set_attr"
                sub["attr"] = str(attr)
                sub["value"] = str(val)
                out.append(sub)
            continue

        idx += 1
        op_id = o.get("op_id") or (o.get("id") if o.get("target") and o.get("id") != o.get("target") else None) or f"OP{idx}"
        o["id"] = str(op_id)
        out.append(o)
    return out


def _chart_warnings_to_exceptions(warns, fig_name):
    excs = []
    for w in (warns or ()):
        ws = str(w or "").strip()
        if not ws:
            continue
        low = ws.lower()
        if "gap, not 0" in low or "missing->none" in low or "n/r" in low:
            excs.append({
                "type": "missing_data",
                "detail": ws,
                "location": fig_name,
                "action": "left as visual gap (N/R), not zero-filled",
            })
    return excs


def _compile_composite_charts(scene_obj, input_dir, stage_dir, fig_stem):
    """If a composite scene panel specifies an inline 'chart' dict, compile it via tf_chart first."""
    sc = copy.deepcopy(scene_obj)
    panels = sc.get("panels")
    if not isinstance(panels, list):
        return sc, None, None, [], []
    chart_dm = None
    chart_pes = None
    chart_findings = []
    chart_excs = []
    for pi, p in enumerate(panels):
        if not isinstance(p, dict):
            continue
        if isinstance(p.get("chart"), dict) and not p.get("chart_svg_path"):
            cspec = copy.deepcopy(p["chart"])
            cspec.setdefault("name", f"{fig_stem}_p{pi+1}_chart")
            if not any(k in cspec for k in ("page", "width_mm", "w_mm")):
                if str(sc.get("layout") or "horizontal").lower() != "vertical":
                    cspec["width_mm"] = 122.0
                    cspec.setdefault("height_mm", 98.0)
            c_svg = os.path.join(stage_dir, f"_{fig_stem}_panel{pi+1}_chart.svg")
            cr = tf_chart.render_chart(cspec, input_dir, out_svg_path=c_svg)
            p["chart_svg_path"] = cr["svg_path"]
            p.pop("chart", None)
            if chart_dm is None:
                chart_dm = cr.get("data_mapping")
            pes = cr.get("plotted_equals_source")
            chart_pes = (pes if chart_pes is None else (bool(chart_pes) and bool(pes)))
            au = cr.get("chart_audit") or {}
            for err in (au.get("errors") or ()):
                chart_findings.append({
                    "code": "CHART", "rule": "CHART", "level": "CONFLICT",
                    "id": f"{fig_stem}:p{pi+1}", "msg": str(err),
                })
            chart_excs.extend(_chart_warnings_to_exceptions(cr.get("warnings"), f"{fig_stem}:panel-{pi+1}"))
    return sc, chart_dm, chart_pes, chart_findings, chart_excs


def cmd_ingest(args):
    paths = tf_ingest.Paths()
    paths.ensure()
    st = tf_ingest.load_state(paths)
    if not st.get("started_at"):
        st["started_at"] = time.time()
    st["requests_est"] = int(st.get("requests_est") or 0) + 1
    st.setdefault("generation", 0)

    u, _ = tf_ingest.index_input(paths)
    brief_info = tf_ingest.write_brief(paths, u)
    digest_info = tf_ingest.write_source_digest(paths, u)
    tools = tf_out.probe_tools()
    dm = tf_ingest.detect_modality(u)

    st.update({
        "case_id": u.case_id,
        "modality": dm.get("mode_str"),
        "requested_outputs": u.requested_outputs,
        "tools_summary": {
            "python": tools.get("python"),
            "cjk_font": tools.get("cjk_font"),
            "playwright": bool((tools.get("modules") or {}).get("playwright")),
            "fitz": bool((tools.get("modules") or {}).get("fitz")),
            "chrome": bool((tools.get("cmds") or {}).get("chrome")),
        },
    })
    tf_ingest.save_state(paths, st)

    lines = tf_ingest.format_ingest_stdout(paths, u, brief_info, digest_info)
    for ln in lines:
        print(ln)

    rsvgs = list((u.requested_outputs or {}).get("svg_filenames") or ())
    stems = [_safe_stem(fn) for fn in rsvgs] or ["figure1"]
    img_hints = []
    for fp in (u.pdf_figure_pages or ())[:4]:
        img_hints.append(fp["png"].replace(os.sep, "/"))
    for sr in (u.supplied_rasters or ())[:4]:
        img_hints.append(os.path.join(paths.input_dir, sr).replace(os.sep, "/"))

    draft_ext = ".ops.json" if (dm.get("mode_str") == "edit-svg") else (".chart.json" if dm.get("mode_str") == "chart" else ".scene.json")
    print("QUICKREF (no need to run `help` or re-read case.json — brief.md + source_digest.txt hold full directives):")
    if draft_ext == ".ops.json":
        print("  ops.json: {source:'artifacts/orig.svg', out_name:'<req>.svg', ops:[{op:'set_text',match:'old',occurrence:2,new:'new'}, {op:'set_style',id:'x',style:{fill:'#..',stroke:'#..'}}, {op:'reverse_arrow',id:'e'}, {op:'rewire',id:'e',to_box:'b',to_side:'left'}, {op:'insert',parent:'layer',svg:'<g .../>'}]}")
    elif draft_ext == ".chart.json":
        print("  chart.json: {name:'<stem>', chart_type:'bar|grouped_bar|stacked_bar|barh|line|scatter|dual_axis|box|heatmap|subplots', data:'artifacts/file.csv|xlsx#Sheet', x:'col', y:['c1','c2'], err:['e1','e2'], highlight:'name', show_values:true, title:'...', xlabel:'...', ylabel:'...', source_note:'...', conflict_note:'...'}")
    else:
        print("  scene.json (OMIT x,y,w,h! tf_forge auto-layouts zones + row/col cleanly with zero overlaps; use dx/dy only for polish nudges):")
        print("    {fig_id:'F1', name:'<stem>', kind:'apparatus|route|mechanism|composite', lang:'zh|en', canvas:{preset:'wide'}, claims:[{id:'C1',src:'UNIT',claim:'...',visual_check:'...'}], zones:[{id:'Z1',label:'...',tone:'feed|reaction|separation|analysis|extracellular|membrane|cytoplasm|organelle|nucleus'}], nodes:[{id:'N1',assembly:'cylinder|mfc|bubbler|tube_furnace|photoreactor|lamp|filter|condenser|cold_trap|scrubber|electrolyzer|h_cell|bioreactor|pump|valve|valve_3way|mixer|analyzer|sensor_probe|membrane_bar|receptor|protein|small_molecule|vesicle|dna_gene|stage_card|callout_box',label:'...',params:[...],zone:'Z1',row:0,col:0,inside:'PARENT_ID',ptm:'p-Ser32',src:'UNIT'}], edges:[{id:'E1',from:'N1',to:'N2',from_port:'outlet',to_port:'inlet',kind:'material|energy|signal|physical|recycle|waste|sequence|activate|inhibit|catalyze|bind|sampling_offline',label:'...',src:'UNIT'}], notes:[...]}")
        print("  ports (use standard ports only; NEVER write probe scenes): generic(inlet,outlet,n,s,e,w) work on ALL nodes; tube_furnace(inlet,outlet,tc,inside); h_cell/electrolyzer(gas_in,gas_out,cathode,anode,re,we,ce); condenser(inlet,outlet,coolant_in,coolant_out,condensate); scrubber(inlet,outlet,drain,exhaust); analyzer(inlet,sample,exhaust).")
        if "chart" in (dm.get("modes") or ()):
            print("  chart.json: {name:'<stem>', chart_type:'bar|grouped_bar|stacked_bar|barh|line|scatter|dual_axis|box|heatmap|subplots', data:'artifacts/file.csv|xlsx#Sheet', x:'col', y:['c1','c2'], err:['e1','e2'], highlight:'name', show_values:true, title:'...', xlabel:'...', ylabel:'...', source_note:'...', conflict_note:'...'}")
        print("  composite: {kind:'composite', layout:'horizontal', panels:[{tag:'(a)',title:'...',scene:{...}},{tag:'(b)',title:'...',chart:{chart_type:'line|bar',data:'artifacts/f.csv',x:'...',y:[...],err:[...]}}]}")
    print("  manifest.json (write alongside drafts if any N/R/conflict/custom contract fields): {issues:[{type:'missing_parameter|conflicting_information|missing_data',detail:'...',src:'UNIT',action:'...'}], reqs:[...], fields:{...}}")
    print("NEXT:")
    print(f"  1. Read {brief_info['path'].replace(os.sep, '/')} and {digest_info['path'].replace(os.sep, '/')}.")
    if img_hints:
        print(f"  2. View EVERY figure/raster via read_image BEFORE drafting: {', '.join(img_hints)}")
    print(f"  3. Author draft JSON in {paths.draft_dir.replace(os.sep, '/')}/ (exact stems: {', '.join(s + draft_ext for s in stems)}) + work/manifest.json, then run `tracefig.py build`.")
    return 0


def cmd_build(args):
    t_build0 = time.monotonic()
    paths = tf_ingest.Paths()
    paths.ensure()
    u = _load_units(paths)
    st = tf_ingest.load_state(paths)
    if not st.get("started_at"):
        st["started_at"] = time.time()
    gen = int(st.get("generation") or 0) + 1
    st["generation"] = gen
    st["requests_est"] = int(st.get("requests_est") or 0) + 1

    tools = tf_out.probe_tools()
    env_prov = u.resources_yaml or tf_out.probe_env_provenance(paths.input_dir)
    manifest = tf_ingest.load_json(paths.manifest_json, None)
    if not isinstance(manifest, dict):
        alt_mf = os.path.join(paths.draft_dir, "manifest.json")
        manifest = tf_ingest.load_json(alt_mf, {}) if os.path.isfile(alt_mf) else {}
    if not isinstance(manifest, dict):
        manifest = {}

    gen_stage = os.path.join(paths.stage_dir, f"gen-{gen}")
    if os.path.isdir(gen_stage):
        shutil.rmtree(gen_stage, ignore_errors=True)
    os.makedirs(gen_stage, exist_ok=True)

    draft_files = sorted(os.listdir(paths.draft_dir)) if os.path.isdir(paths.draft_dir) else []
    scene_files = [f for f in draft_files if f.lower().endswith(".scene.json")]
    chart_files = [f for f in draft_files if f.lower().endswith(".chart.json")]
    ops_files = [f for f in draft_files if f.lower().endswith(".ops.json")]
    raw_svgs = [f for f in draft_files if f.lower().endswith(".svg") and not f.startswith("_")]

    figures = []
    findings = []
    change_records = []
    export_jobs = []
    staged_files = {}
    before_jobs = []
    all_claims = []
    compile_errors = []
    seen_stems = set()
    dpi_default = tf_ingest.parse_dpi(manifest.get("dpi") or (u.workorder or {}).get("dpi"), 300)

    # 1. Scene & Composite drafts (*.scene.json)
    req_stems = {_safe_stem(fn) for fn in ((u.requested_outputs or {}).get("svg_filenames") or ())}
    for fn in scene_files:
        fpath = os.path.join(paths.draft_dir, fn)
        sc = tf_ingest.load_json(fpath, None)
        if not isinstance(sc, dict):
            compile_errors.append(f"{fn}: invalid JSON object")
            findings.append({"code": "DRAFT", "rule": "DRAFT", "level": "CONFLICT", "id": fn, "msg": "invalid JSON"})
            continue
        file_stem = _draft_stem(fn, ".scene.json")
        json_stem = _safe_stem(sc.get("name")) if sc.get("name") else ""
        stem = file_stem if (file_stem in req_stems) else (json_stem or file_stem)
        seen_stems.add(stem)
        dpi = tf_ingest.parse_dpi(sc.get("dpi"), dpi_default)
        svg_p = os.path.join(gen_stage, f"{stem}.svg")
        pdf_p = os.path.join(gen_stage, f"{stem}.pdf")
        png_p = os.path.join(gen_stage, f"{stem}.png")
        try:
            sc_prepped, comp_dm, comp_pes, comp_finds, comp_excs = _compile_composite_charts(sc, paths.input_dir, gen_stage, stem)
            svg_str, ir = tf_forge.compile_scene(sc_prepped, out_svg_path=svg_p)
            svg_str2, _ = tf_forge.compile_scene(sc_prepped, out_svg_path=None)
            rebuild_bytes = svg_str2.encode("utf-8")
        except Exception as exc:
            compile_errors.append(f"{fn}: compile_scene failed: {exc}")
            findings.append({"code": "COMPILE", "rule": "COMPILE", "level": "CONFLICT", "id": stem, "msg": str(exc)})
            continue

        meta = {
            "entities": ir.get("nodes") or [],
            "edges": ir.get("edges") or [],
            "acks": sc.get("acks") or sc.get("ack") or [],
            "allow_cycles": bool(sc.get("allow_cycles")),
        }
        sem_finds = tf_ingest.check_svg_semantics(meta, u)
        for c in (sc.get("claims") or ()):
            if isinstance(c, dict):
                all_claims.append((stem, c))
        fig = {
            "name": stem,
            "fig": sc.get("fig_id") or stem,
            "kind": str(sc.get("kind") or "apparatus"),
            "source": "forge",
            "svg": svg_p,
            "pdf": pdf_p,
            "png": png_p,
            "dpi": dpi,
            "page_mm": [float(ir["width_mm"]), float(ir["height_mm"])],
            "rebuild_bytes": rebuild_bytes,
            "meta": meta,
            "findings": sem_finds + comp_finds,
            "claims": list(sc.get("claims") or ()),
        }
        if comp_dm is not None:
            fig["data_mapping"] = comp_dm
        if comp_pes is not None:
            fig["plotted_equals_source"] = comp_pes
        if comp_excs:
            fig["chart_exceptions"] = comp_excs
        figures.append(fig)
        export_jobs.append({"id": stem, "name": stem, "svg": svg_p, "pdf": pdf_p, "png": png_p, "page_mm": fig["page_mm"], "dpi": dpi, "audit_dom": True})

    # 2. Standalone Chart drafts (*.chart.json)
    for fn in chart_files:
        fpath = os.path.join(paths.draft_dir, fn)
        cs = tf_ingest.load_json(fpath, None)
        if not isinstance(cs, dict):
            compile_errors.append(f"{fn}: invalid JSON object")
            findings.append({"code": "DRAFT", "rule": "DRAFT", "level": "CONFLICT", "id": fn, "msg": "invalid JSON"})
            continue
        file_stem = _draft_stem(fn, ".chart.json")
        json_stem = _safe_stem(cs.get("name")) if cs.get("name") else ""
        stem = file_stem if (file_stem in req_stems) else (json_stem or file_stem)
        if stem in seen_stems:
            continue
        seen_stems.add(stem)
        dpi = tf_ingest.parse_dpi(cs.get("dpi"), dpi_default)
        svg_p = os.path.join(gen_stage, f"{stem}.svg")
        pdf_p = os.path.join(gen_stage, f"{stem}.pdf")
        png_p = os.path.join(gen_stage, f"{stem}.png")
        try:
            cr = tf_chart.render_chart(cs, paths.input_dir, out_svg_path=svg_p)
            cr2 = tf_chart.render_chart(cs, paths.input_dir, out_svg_path=None)
            rebuild_bytes = cr2["svg"].encode("utf-8")
        except Exception as exc:
            compile_errors.append(f"{fn}: render_chart failed: {exc}")
            findings.append({"code": "CHART", "rule": "CHART", "level": "CONFLICT", "id": stem, "msg": str(exc)})
            continue

        au = cr.get("chart_audit") or {}
        c_finds = [
            {"code": "CHART", "rule": "CHART", "level": "CONFLICT", "id": stem, "msg": str(err)}
            for err in (au.get("errors") or ())
        ]
        fig = {
            "name": stem,
            "fig": cs.get("id") or stem,
            "kind": "chart",
            "source": "forge_chart",
            "svg": svg_p,
            "pdf": pdf_p,
            "png": png_p,
            "dpi": dpi,
            "page_mm": list(cr.get("page_mm") or [180.0, 110.0]),
            "rebuild_bytes": rebuild_bytes,
            "data_mapping": cr.get("data_mapping"),
            "plotted_equals_source": cr.get("plotted_equals_source"),
            "chart_exceptions": _chart_warnings_to_exceptions(cr.get("warnings"), stem),
            "findings": c_finds,
        }
        figures.append(fig)
        export_jobs.append({"id": stem, "name": stem, "svg": svg_p, "pdf": pdf_p, "png": png_p, "page_mm": fig["page_mm"], "dpi": dpi, "audit_dom": True})

    # 3. Supplied-SVG Edit drafts (*.ops.json)
    for fn in ops_files:
        fpath = os.path.join(paths.draft_dir, fn)
        odoc = tf_ingest.load_json(fpath, None)
        if not isinstance(odoc, dict):
            compile_errors.append(f"{fn}: invalid JSON object")
            findings.append({"code": "DRAFT", "rule": "DRAFT", "level": "CONFLICT", "id": fn, "msg": "invalid JSON"})
            continue
        src_path = _resolve_input_file(
            odoc.get("source") or odoc.get("input_svg") or odoc.get("source_svg"),
            paths.input_dir,
            u.supplied_svgs or (),
        )
        if not src_path:
            compile_errors.append(f"{fn}: source SVG not found ({odoc.get('source')!r})")
            findings.append({"code": "EDIT", "rule": "EDIT", "level": "CONFLICT", "id": fn, "msg": "source SVG not found"})
            continue
        req_svgs = list((u.requested_outputs or {}).get("svg_filenames") or ())
        default_stem = _draft_stem(fn, ".ops.json")
        if odoc.get("out_name") or odoc.get("name"):
            stem = _safe_stem(odoc.get("out_name") or odoc.get("name"))
        elif len(ops_files) == 1 and len(req_svgs) == 1:
            stem = _safe_stem(req_svgs[0])
        else:
            stem = default_stem
        seen_stems.add(stem)
        dpi = tf_ingest.parse_dpi(odoc.get("dpi"), dpi_default)
        svg_p = os.path.join(gen_stage, f"{stem}.svg")
        pdf_p = os.path.join(gen_stage, f"{stem}.pdf")
        png_p = os.path.join(gen_stage, f"{stem}.png")
        raw_bytes = open(src_path, "rb").read()
        norm_ops = _normalize_edit_ops(odoc.get("ops") or odoc.get("edits") or ())
        pr = tf_edit.patch_svg(raw_bytes, norm_ops, units=_EditUnitsProxy(u))
        if pr.get("errors"):
            for err in pr["errors"]:
                compile_errors.append(f"{fn}: {err}")
                findings.append({"code": "EDIT", "rule": "EDIT", "level": "CONFLICT", "id": stem, "msg": str(err)})
            continue
        pr2 = tf_edit.patch_svg(raw_bytes, norm_ops, units=_EditUnitsProxy(u))
        with open(svg_p, "wb") as fh:
            fh.write(pr["new_bytes"])

        # Prepare BEFORE render in the SAME batch export call
        bef_id = f"__before__{stem}"
        bef_svg = os.path.join(gen_stage, f"_{stem}_before.svg")
        bef_pdf = os.path.join(gen_stage, f"_{stem}_before.pdf")
        bef_png = os.path.join(gen_stage, f"_{stem}_before.png")
        with open(bef_svg, "wb") as fh:
            fh.write(raw_bytes)

        chgs = list(pr.get("changes") or ())
        for c in chgs:
            c.setdefault("figure", stem)
        change_records.extend(chgs)
        fig = {
            "name": stem,
            "fig": odoc.get("fig_id") or stem,
            "kind": "edit-svg",
            "source": "patch",
            "svg": svg_p,
            "pdf": pdf_p,
            "png": png_p,
            "dpi": dpi,
            "rebuild_bytes": pr2.get("new_bytes"),
            "patch_changes": chgs,
            "allow_noop": bool(odoc.get("allow_noop")),
            "preservation_ratio": pr.get("preservation_ratio"),
            "findings": [],
        }
        figures.append(fig)
        export_jobs.append({"id": stem, "name": stem, "svg": svg_p, "pdf": pdf_p, "png": png_p, "dpi": dpi, "audit_dom": True, "is_patch": True})
        export_jobs.append({"id": bef_id, "name": bef_id, "svg": bef_svg, "pdf": bef_pdf, "png": bef_png, "dpi": min(200, dpi), "audit_dom": False})
        before_jobs.append({
            "fig": fig, "stem": stem, "bef_id": bef_id, "bef_png": bef_png, "after_png": png_p,
            "ba_name": odoc.get("before_after_name") or odoc.get("before_after"),
            "edit_bboxes": pr.get("edit_bboxes") or [],
            "viewbox": pr.get("viewbox"),
            "src_base": os.path.basename(src_path),
            "changes": chgs,
        })

    # 4. Fallback: raw adopted SVG directly in draft/ if no matching JSON draft produced that stem
    for fn in raw_svgs:
        stem = _safe_stem(fn)
        if stem in seen_stems:
            continue
        seen_stems.add(stem)
        svg_src = os.path.join(paths.draft_dir, fn)
        svg_p = os.path.join(gen_stage, f"{stem}.svg")
        pdf_p = os.path.join(gen_stage, f"{stem}.pdf")
        png_p = os.path.join(gen_stage, f"{stem}.png")
        shutil.copyfile(svg_src, svg_p)
        raw_b = open(svg_p, "rb").read()
        fig = {
            "name": stem, "fig": stem, "kind": "adopt", "source": "adopt",
            "svg": svg_p, "pdf": pdf_p, "png": png_p, "dpi": dpi_default,
            "rebuild_bytes": raw_b, "findings": [],
        }
        figures.append(fig)
        export_jobs.append({"id": stem, "name": stem, "svg": svg_p, "pdf": pdf_p, "png": png_p, "dpi": dpi_default, "audit_dom": True})

    if not figures and not compile_errors:
        print(f"BUILD_ERR: no draft files found in {paths.draft_dir.replace(os.sep, '/')}/ (expected *.scene.json, *.chart.json, or *.ops.json)")
        return 2

    # 5. Single-pass Chromium batch export + DOM audit
    if export_jobs:
        batch_res = tf_out.export_figures_batch(export_jobs, tools=tools, paths=paths, units=u, timeout=60.0)
        for fg in figures:
            er = batch_res.get(fg["name"]) or {}
            fg.update({
                "pdf": er.get("pdf") or fg.get("pdf"),
                "png": er.get("png") or fg.get("png"),
                "pdf_ok": bool(er.get("pdf_ok")),
                "png_ok": bool(er.get("png_ok")),
                "backend": er.get("backend"),
                "png_tool": er.get("png_tool"),
                "glyphs_ok": er.get("glyphs_ok"),
                "browser_version": er.get("browser_version"),
                "dom_audit": er.get("dom_audit"),
                "fix_lines": er.get("fix_lines") or [],
                "page_mm": er.get("page_mm") or fg.get("page_mm"),
            })
            if os.path.isfile(fg["svg"]):
                staged_files[f"{fg['name']}.svg"] = fg["svg"]
            if fg.get("pdf_ok") and fg.get("pdf") and os.path.isfile(fg["pdf"]):
                staged_files[f"{fg['name']}.pdf"] = fg["pdf"]
            if fg.get("png_ok") and fg.get("png") and os.path.isfile(fg["png"]):
                staged_files[f"{fg['name']}.png"] = fg["png"]

        # 6. Annotated BEFORE/AFTER PNGs for edited SVGs (honoring explicit requested before-after filename!)
        req_ba = [
            fn for fn in ((u.requested_outputs or {}).get("all_filenames") or ())
            if fn.lower().endswith(".png") and ("before" in fn.lower() and "after" in fn.lower())
        ]
        for b_idx, bj in enumerate(before_jobs):
            br = batch_res.get(bj["bef_id"]) or {}
            if br.get("png_ok") and bj["fig"].get("png_ok"):
                ba_name = bj.get("ba_name") or (req_ba[b_idx] if b_idx < len(req_ba) else f"{bj['stem']}-before-after.png")
                ba_path = os.path.join(gen_stage, ba_name)
                clines = [
                    f"{c.get('element', '?')}: {c.get('change', 'edit')} ({str(c.get('before'))[:28]} -> {str(c.get('after'))[:28]})"
                    for c in bj["changes"][:12]
                ]
                mres = tf_edit.make_before_after_png(
                    br["png"], bj["fig"]["png"], ba_path,
                    edit_bboxes=bj["edit_bboxes"], change_lines=clines,
                    viewbox=bj["viewbox"],
                    before_label=f"BEFORE: {bj['src_base']}",
                    after_label=f"AFTER: {bj['stem']}.svg",
                )
                if mres.get("ok") and os.path.isfile(ba_path):
                    bj["fig"]["before_after"] = ba_name
                    staged_files[ba_name] = ba_path

    # 7. Build contract-native result.json, sidecars, figure_review.md, and atomic publish + independent raw-contract check
    res, _ = tf_out.build_result(
        paths, u, manifest, figures, findings, tools, env_prov,
        change_records=change_records, prev_state=st,
        started_at=st.get("started_at"), requests_est=st.get("requests_est", 0),
    )
    for sc_rel in tf_out.write_sidecars(res, gen_stage, staged_files):
        staged_files[sc_rel] = os.path.join(gen_stage, sc_rel)
    review_md = tf_out.render_figure_review(res, u, figures, findings, change_records)
    res_yaml_text = None
    if tf_out.wants_resources_yaml(u, env_prov):
        tmp_ry = os.path.join(gen_stage, "resources.yaml")
        tf_out.write_resources_yaml(tmp_ry, env_prov, tools, figures)
        res_yaml_text = tf_ingest.read_text(tmp_ry)

    pub = tf_out.publish(paths, staged_files, res, review_md, res_yaml_text, gen=gen, state=st, protect_complete=True)

    cs = res.get("checks_summary") or {}
    k_gates = cs.get("k_gates") or {}
    min_pt = cs.get("smallest_text_pt")
    dom_n = int(cs.get("dom_issues") or 0)
    cfl_n = sum(1 for f in findings if isinstance(f, dict) and f.get("level") == "CONFLICT")
    score = tf_out.score_build(res.get("status"), min_pt, dom_n, cfl_n)
    st.setdefault("history", []).append({
        "gen": gen, "status": res.get("status"), "score": list(score),
        "dom_issues": dom_n, "min_text_pt": min_pt, "files": sorted(pub.keys()),
    })
    st["last_score"] = list(score)
    tf_ingest.save_state(paths, st)

    # 8. Crisp agent-facing report
    kg_s = " ".join(f"{k}={v}" for k, v in k_gates.items())
    rc_ok = cs.get("raw_contract_ok", True)
    build_s = round(time.monotonic() - t_build0, 1)
    exc_n = int(cs.get("exceptions_total") or len(res.get("exceptions") or ()))
    fix_all = [ln for fg in figures for ln in (fg.get("fix_lines") or ())]
    out_pngs = [f"{paths.out_dir.replace(os.sep, '/')}/{k}" for k in sorted(pub) if k.lower().endswith(".png")]
    is_comp_ok = str(res.get("status") or "").lower() in ("complete", "completed") and rc_ok and not compile_errors
    sess_s = tf_ingest.elapsed(st)
    p0_tags = (":bad-path]", ":id-leak]", ":tbar]", ":rev-arrow]", ":phantom-legend]", ":small-text]", ":clipped]", ":cjk-tofu]", ":polygon]", ":arc-cmd]")
    p0_fixes = [ln for ln in fix_all if any(t in ln for t in p0_tags)]
    b04_cfls = [b4 for fg in figures for b4 in (fg.get("b04") or ()) if b4.get("level") == "CONFLICT" and not b4.get("acked")]
    ship_now = is_comp_ok and not p0_fixes and not b04_cfls and (sess_s >= 210 or gen >= 2)
    ship_tag = " | SHIP_READY (STOP REBUILDING)" if ship_now else ""
    print(f"BUILD gen={gen} status={res.get('status')} build_s={build_s}s session_s={sess_s}s figs={len(figures)} exceptions={exc_n} raw_contract={'OK' if rc_ok else 'FAIL'}{ship_tag}")
    print(f"GATES: {kg_s} | min_pt={min_pt} | dom_issues={dom_n} | result_bytes={pub.get('result.json', {}).get('bytes', 0)}")
    cc_rec = (tf_out._get_sc_rec(res) or {}).get("cc") or {}
    for gc in (cc_rec.get("gating") or ()):
        if isinstance(gc, dict) and gc.get("result") != "pass":
            print(f"GATE_FAIL [{gc.get('id')}]: {gc.get('detail')}")
    if exc_n == 0 and not ship_now:
        print("NOTE: exceptions=0 in result.json; if source has N/R parameters, conflicts, or missing data, add them to work/manifest.json['issues'] and re-run `tracefig.py build` (~8s; NEVER hand-edit result.json).")
    for fg in figures:
        pm = fg.get("page_mm")
        pm_s = f"{pm[0]:.1f}x{pm[1]:.1f}mm" if pm and len(pm) == 2 else "-"
        px = fg.get("png_px")
        px_s = f"{px[0]}x{px[1]}" if px and len(px) == 2 else "-"
        ba_s = f" ba={fg['before_after']}" if fg.get("before_after") else ""
        print(f"  FIG {fg['name']}: svg={fg.get('svg_ok')} pdf={fg.get('pdf_ok')} png={fg.get('png_ok')} {pm_s} {px_s} min_pt={fg.get('smallest_text_pt')} backend={fg.get('backend')}{ba_s}")

    if compile_errors:
        print("COMPILE_ERRORS:")
        for ce in compile_errors[:8]:
            print(f"  - {ce}")

    if res.get("raw_contract_errors"):
        print("RAW_CONTRACT_ERRORS:")
        for rce in res["raw_contract_errors"][:8]:
            print(f"  - {rce}")

    if ship_now:
        print(f"SHIP_READY: status={res.get('status')}, K1-K6=pass, raw_contract=OK (gen={gen}, session_s={sess_s}s, p0_dom=0). STOP REBUILDING; view unread latest PNG once and deliver final answer.")
        fix_show = []
    else:
        fix_show = fix_all
    if fix_show:
        print("DOM_FIXES:")
        for ln in fix_show[:12]:
            print(f"  {ln}")

    for fg in figures:
        ll = fg.get("language_lock") or {}
        if ll.get("ok") is False:
            print(f"LANG_WARN [{fg['name']}]: {ll.get('msg')}")
        for b4 in (fg.get("b04") or ())[:6]:
            if b4.get("acked"):
                continue
            if b4.get("level") == "CONFLICT" or (b4.get("level") == "WARN" and not ship_now):
                print(f"B04_{b4['level']} [{fg['name']}]: {b4.get('msg')}")

    if all_claims and not ship_now:
        print("CLAIMS_CHECKLIST (verify every claim visually in rendered PNGs):")
        for stem, c in all_claims[:12]:
            print(f"  [{stem}:{c.get('id', '?')}] ({c.get('src', '-')}) {c.get('claim', '')} -> check: {c.get('visual_check', '')}")

    if ship_now:
        print("NEXT:")
        if out_pngs:
            print(f"  1. If you have not yet viewed the latest PNG(s), call read_image once on: {', '.join(out_pngs)}")
        print("  2. Deliver your concise final answer NOW with status, delivered files, and exceptions. Do NOT rebuild or run extra verification commands.")
    else:
        print("NEXT:")
        if out_pngs:
            print(f"  1. Call read_image on EVERY rendered PNG: {', '.join(out_pngs)}")
        print("  2. Verify every source claim, flow direction, offline sampling vs online pipe, N/R gap, language match, and zero overlaps/clipping.")
        if fix_all or compile_errors or res.get("raw_contract_errors") or not is_comp_ok:
            print("  3. Fix the listed issues in draft JSON / manifest.json and run `tracefig.py build` again (or `tracefig.py undo` to restore last complete snapshot).")
        else:
            print("  3. Clean build (dom_issues=0): if visual inspection of the rendered PNGs looks clean, deliver your final answer directly (no manual crop scripts or extra rebuilds needed); otherwise refine draft JSON once and run `tracefig.py build`.")
    return 0 if (not compile_errors and rc_ok) else 1


def cmd_undo(args):
    paths = tf_ingest.Paths()
    st = tf_ingest.load_state(paths)
    if args.gen is not None:
        gd = os.path.join(paths.versions_dir, f"gen-{int(args.gen)}")
        if not os.path.isdir(gd):
            print(f"UNDO_ERR: generation snapshot not found: {gd}")
            return 1
        restored = []
        for fn in sorted(os.listdir(gd)):
            sf = os.path.join(gd, fn)
            if os.path.isfile(sf):
                shutil.copyfile(sf, os.path.join(paths.out_dir, fn))
                restored.append(fn)
        print(f"UNDO_OK gen={args.gen} restored={len(restored)} files={restored}")
        return 0
    if tf_out.restore_last_complete(paths, st):
        lc = st.get("last_complete_out") or {}
        print(f"UNDO_OK restored last_complete gen={lc.get('gen')} files={lc.get('files')}")
        return 0
    print("UNDO_ERR: no previous complete output snapshot found")
    return 1


def cmd_inspect_svg(args):
    paths = tf_ingest.Paths()
    p = args.svg
    if not os.path.isfile(p):
        cand = _resolve_input_file(p, paths.input_dir, [])
        if cand:
            p = cand
        elif os.path.isfile(os.path.join(paths.out_dir, p)):
            p = os.path.join(paths.out_dir, p)
    if not os.path.isfile(p):
        print(f"INSPECT_ERR: SVG not found: {args.svg}")
        return 1
    print(tf_edit.format_inventory(open(p, "rb").read(), args.filter))
    return 0


_HELP_TOPICS = {
    "assemblies": (
        "PARAMETRIC ASSEMBLIES (draft/<stem>.scene.json -> nodes[].assembly):\n"
        "  Apparatus: cylinder (outlet), mfc (inlet,outlet,signal), bubbler (inlet,outlet; heated:bool),\n"
        "    tube_furnace (inlet,outlet,tc,inside), photoreactor (inlet,outlet,light_in,coolant_in,coolant_out,tc,inside),\n"
        "    lamp (light_out), filter (light_in,light_out), condenser (inlet,outlet,coolant_in,coolant_out,condensate),\n"
        "    cold_trap (inlet,outlet,drain), scrubber (inlet,outlet,drain,exhaust), electrolyzer (gas_in,gas_out,cathode,anode,catholyte_in,catholyte_out,anolyte_in,anolyte_out,re,we,ce),\n"
        "    h_cell (cathode,anode,re,gas_in,gas_out), bioreactor (feed,gas_in,exhaust,coolant_in,coolant_out,sample,do_probe),\n"
        "    distillation_col (feed,overhead,bottoms), pump, valve, valve_3way (inlet,outlet,branch), mixer, heat_exchanger,\n"
        "    microfluidic_chip, analyzer (inlet,sample,exhaust), optical_laser, optical_lens, optical_mirror, detector, sensor_probe.\n"
        "  Bio/Route: membrane_bar, receptor (ligand,signal), protein (ptm:'p-Thr172'), small_molecule, vesicle, dna_gene,\n"
        "    stage_card (step:1), callout_box, box (supports inside:'PARENT_ID' for physical containment).\n"
        "  Edge kinds: material, energy, signal, control, physical (undirected, no arrow), recycle, waste, sequence,\n"
        "    dependency, activate, inhibit (red T-bar), catalyze (purple circle), bind (blue diamond), sampling_offline (dashed offline tap).\n"
        "  Composite: kind='composite', layout='horizontal', panels=[{tag:'(a)',title:'...',scene:{...}},{tag:'(b)',title:'...',chart:{...}}]."
    ),
    "chart": (
        "CHART JSON (draft/<stem>.chart.json):\n"
        "  Required: chart_type (bar|grouped_bar|stacked_bar|barh|line|scatter|dual_axis|box|heatmap|subplots),\n"
        "    data ('artifacts/file.csv' or 'artifacts/file.xlsx#SheetName' or inline rows), x (col), y (col or [cols]).\n"
        "  Optional: name, title, subtitle, xlabel, ylabel, y2, y2label, err (col or [cols]), highlight, show_values,\n"
        "    source_note, conflict_note, hline, vline, log_y, fit ('linear'), sig_brackets, page ('single'|'double'|'wide').\n"
        "  Rules: Verbatim source values only; N/R or missing cells become visual gaps (NEVER zero-filled); hidden XLSX sheets skipped."
    ),
    "edit": (
        "SUPPLIED-SVG EDIT JSON (draft/<stem>.ops.json):\n"
        "  Keys: source ('artifacts/orig.svg'), out_name ('requested-name.svg'), ops: [...]\n"
        "  Ops:\n"
        "    set_text:      {op:'set_text', id:'elem-id' OR match:'old text', occurrence:2, new:'replacement'}\n"
        "    set_style:     {op:'set_style', id:'elem-id', style:{fill:'#e0f2fe', stroke:'#0369a1'}}\n"
        "    set_attr:      {op:'set_attr', id:'elem-id', attr:'stroke-dasharray', value:'6,4'}\n"
        "    move:          {op:'move', id:'elem-id', dx:12, dy:-6}\n"
        "    reverse_arrow: {op:'reverse_arrow', id:'arrow-id'}  (handles orient='auto', 'auto-start-reverse', fixed angle, manual heads)\n"
        "    rewire:        {op:'rewire', id:'edge-id', to_box:'target-id', to_side:'left', from_box:'src-id', from_side:'right'}\n"
        "    insert:        {op:'insert', parent:'layer-labels', svg:'<g id=\"new1\">...</g>'}\n"
        "    delete:        {op:'delete', id:'old-id'}\n"
        "  Tip: run `tracefig.py inspect-svg artifacts/<file>.svg` to inspect all IDs, bboxes, and arrow facts."
    ),
    "manifest": (
        "MANIFEST JSON (/app/work/manifest.json — optional):\n"
        "  reqs:      [{id:'R1', from:'wo:...', text:'...', status:'met|partly|blocked|not_applicable', by:['fig.svg'], why:'...'}]\n"
        "  issues:    [{type:'missing_parameter|conflicting_information|ambiguous_description|missing_data', detail:'...', src:'P01', action:'...'}]\n"
        "  decisions: [{topic:'...', choice:'...', why:'...'}]\n"
        "  fields:    {<custom_output_contract_key>: <exact typed value>}"
    ),
}


def cmd_help(args):
    topic = str(args.topic or "assemblies").strip().lower()
    if topic == "all":
        for k in ("assemblies", "chart", "edit", "manifest"):
            print(_HELP_TOPICS[k])
            print()
        return 0
    if topic not in _HELP_TOPICS:
        print(f"Unknown topic {topic!r}. Choose from: {', '.join(sorted(_HELP_TOPICS))} or all")
        return 1
    print(_HELP_TOPICS[topic])
    return 0


def _preflight_tree(root_dir):
    errs = []
    files = []
    for fd, ds, ns in os.walk(root_dir):
        ds[:] = sorted(ds)
        for n in sorted(ns):
            full = os.path.join(fd, n)
            rel = os.path.relpath(full, root_dir).replace("\\", "/")
            files.append((rel, full, os.path.getsize(full)))
    if len(files) > 16:
        errs.append(f"file count {len(files)} > 16")
    total_b = sum(sz for _, _, sz in files)
    if total_b >= 2_000_000:
        errs.append(f"total bytes {total_b} >= 2,000,000")
    rels = {r for r, _, _ in files}
    for req in ("SKILL.md", "GITHUB_URL.txt", "scripts/tracefig.py", "resources/styles.json"):
        if req not in rels:
            errs.append(f"missing required file: {req}")
    for rel, full, sz in files:
        if any(ord(c) >= 128 for c in rel):
            errs.append(f"non-ASCII path: {rel}")
        if "__pycache__" in rel or rel.endswith((".pyc", ".pyo")):
            errs.append(f"bytecode artifact in export: {rel}")
        if sz >= 500_000:
            errs.append(f"file >= 500 KB: {rel} ({sz} B)")
        if rel.endswith(".py"):
            src = open(full, "r", encoding="utf-8").read()
            try:
                ast.parse(src, filename=rel, feature_version=(3, 8))
            except SyntaxError as exc:
                errs.append(f"Py3.8 syntax error in {rel}: {exc}")
        elif rel == "resources/styles.json":
            try:
                json.loads(open(full, "r", encoding="utf-8").read())
            except Exception as exc:
                errs.append(f"invalid styles.json: {exc}")
        elif rel == "SKILL.md":
            txt = open(full, "r", encoding="utf-8").read()
            if sz > 5600:
                errs.append(f"SKILL.md too large ({sz} B > 5600 B)")
            if not re.match(r"^---\s*\nname:\s*weekly-skill\b", txt):
                errs.append("SKILL.md frontmatter must start with 'name: weekly-skill'")
    return errs, len(files), total_b


def cmd_preflight(args):
    target = os.path.abspath(args.target)
    tmp_dir = None
    try:
        if os.path.isfile(target) and target.lower().endswith(".zip"):
            tmp_dir = os.path.join(os.path.dirname(target), f"._pf_{os.getpid()}")
            if os.path.isdir(tmp_dir):
                shutil.rmtree(tmp_dir, ignore_errors=True)
            with zipfile.ZipFile(target, "r") as zf:
                zf.extractall(tmp_dir)
            check_root = os.path.join(tmp_dir, "weekly-skill") if os.path.isdir(os.path.join(tmp_dir, "weekly-skill")) else tmp_dir
        elif os.path.isdir(target):
            check_root = target
        else:
            print(f"PREFLIGHT_FAIL: target not found: {target}")
            return 1
        errs, nfiles, total_b = _preflight_tree(check_root)
        if errs:
            print(f"PREFLIGHT_FAIL files={nfiles} bytes={total_b}")
            for e in errs:
                print(f"  - {e}")
            return 1
        print(f"PREFLIGHT_OK files={nfiles} bytes={total_b} py38=ok")
        return 0
    finally:
        if tmp_dir and os.path.isdir(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tracefig.py", description=f"TraceFig-Forge v{VERSION} scientific figure compiler")
    sub = ap.add_subparsers(dest="cmd")

    p_in = sub.add_parser("ingest", aliases=["start"], help="Ingest /input, render 180 DPI PDF figure pages, write brief.md + source_digest.txt")
    p_in.set_defaults(func=cmd_ingest)

    p_bd = sub.add_parser("build", help="Compile draft JSONs, export PDF+PNG via Chromium DOM audit, verify raw contract, publish")
    p_bd.set_defaults(func=cmd_build)

    p_un = sub.add_parser("undo", help="Restore last verified complete output snapshot (or specific --gen)")
    p_un.add_argument("--gen", type=int, default=None)
    p_un.set_defaults(func=cmd_undo)

    p_is = sub.add_parser("inspect-svg", help="Print structured ID/bbox/arrow inventory of an SVG")
    p_is.add_argument("svg")
    p_is.add_argument("filter", nargs="?", default=None)
    p_is.set_defaults(func=cmd_inspect_svg)

    p_hp = sub.add_parser("help", help="Show concise schema for assemblies, chart, edit, manifest, or all")
    p_hp.add_argument("topic", nargs="?", default="assemblies")
    p_hp.set_defaults(func=cmd_help)

    p_pf = sub.add_parser("preflight", help="Validate clean Skill export directory or zip")
    p_pf.add_argument("target")
    p_pf.set_defaults(func=cmd_preflight)

    ns = ap.parse_args(argv)
    if not getattr(ns, "func", None):
        ap.print_help()
        return 2
    return int(ns.func(ns) or 0)


if __name__ == "__main__":
    sys.exit(main())
