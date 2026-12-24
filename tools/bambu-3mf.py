#!/usr/bin/env python3
"""
Reusable Bambu Studio / MakerWorld .3mf Inspector, Splitter & Metadata Updater.

Supports:
  - Inspecting plates, objects, sub-parts, filament slots, and Project metadata:
      python3 scripts/bambu-3mf-project.py inspect path/to/project.3mf

  - Exporting a ready-to-edit JSON manifest from an existing .3mf:
      python3 scripts/bambu-3mf-project.py export-manifest path/to/project.3mf -o manifest.json

  - Updating metadata, embedding photos/thumbnails, renaming objects/parts,
    and optionally splitting/reordering plates from a JSON manifest:
      python3 scripts/bambu-3mf-project.py update --config manifest.json

  - Verifying .3mf archive integrity, XML/JSON validity, and on-plate XY bounds:
      python3 scripts/bambu-3mf-project.py verify path/to/project.3mf
"""

import argparse
import datetime
import html
import io
import json
import math
import os
import shutil
import sys
import zipfile
import xml.etree.ElementTree as ET

try:
    from PIL import Image, ImageOps
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

NS_CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
NS_BBL = "http://schemas.bambulab.com/package/2021"
NS_PROD = "http://schemas.microsoft.com/3dmanufacturing/production/2015/06"

LOGICAL_PART_PLATE_GAP = 0.2  # Exact constant (1/5) from BambuStudio PartPlate.cpp


def compute_bambu_cols(plate_count: int) -> int:
    """Exact port of compute_colum_count(int count) from BambuStudio PartPlate.hpp."""
    if plate_count <= 1:
        return 1
    value = math.sqrt(float(plate_count))
    round_val = round(value)
    return int(round_val + 1) if value > round_val else int(round_val)


def parse_plate_dimensions(project_settings_bytes: bytes):
    """Read printable width & depth (default 256x256) from Metadata/project_settings.config."""
    try:
        ps = json.loads(project_settings_bytes.decode("utf-8"))
        area = ps.get("printable_area") or []
        xs, ys = [], []
        for pt in area:
            if "x" in pt:
                x_s, y_s = pt.split("x", 1)
                xs.append(float(x_s))
                ys.append(float(y_s))
        if xs and ys:
            w = max(xs) - min(xs)
            d = max(ys) - min(ys)
            if w > 0 and d > 0:
                return w, d
    except Exception:
        pass
    return 256.0, 256.0


def compute_plate_origin(index_zero_based: int, total_count: int, plate_w: float = 256.0, plate_d: float = 256.0):
    """Exact port of PartPlateList::compute_origin_using_new_size from BambuStudio PartPlate.cpp."""
    cols = compute_bambu_cols(total_count)
    row = index_zero_based // cols
    col = index_zero_based % cols
    stride_x = plate_w * (1.0 + LOGICAL_PART_PLATE_GAP)
    stride_y = plate_d * (1.0 + LOGICAL_PART_PLATE_GAP)
    return (col * stride_x, -row * stride_y)


def require_pil():
    if not HAS_PIL:
        raise RuntimeError(
            "Pillow (PIL) is required when embedding images/thumbnails. Install via: pip install Pillow"
        )


def make_square_png_bytes(img_path: str, size: int) -> bytes:
    require_pil()
    with Image.open(img_path) as im:
        im = ImageOps.exif_transpose(im).convert("RGBA")
        sq = ImageOps.fit(im, (size, size), method=Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        sq.save(buf, format="PNG")
        return buf.getvalue()


def make_clean_jpg_bytes(img_path: str, max_dim: int = 1600, quality: int = 92) -> bytes:
    require_pil()
    with Image.open(img_path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        if max(im.size) > max_dim:
            im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=quality)
        return buf.getvalue()


def unescape_bambu_html(raw_text: str) -> str:
    """Bambu Studio double-escapes HTML metadata on save and runs xml_unescape() after Expat on load."""
    return html.unescape(raw_text or "")


def escape_bambu_html(clean_html: str) -> str:
    """Pre-escape once before ElementTree serialization so raw XML matches bbs_3mf.cpp's 2-level escape."""
    return html.escape(clean_html or "")


def inspect_3mf(path: str):
    print(f"=== {path} ({os.path.getsize(path) / (1024 * 1024):.2f} MB) ===")
    with zipfile.ZipFile(path, "r") as z:
        names = z.namelist()
        ps_bytes = z.read("Metadata/project_settings.config") if "Metadata/project_settings.config" in names else b"{}"
        plate_w, plate_d = parse_plate_dimensions(ps_bytes)
        ps = json.loads(ps_bytes.decode("utf-8", "replace")) if ps_bytes else {}

        print(
            f"Printer: {ps.get('printer_model', 'Unknown')} | Bed: {plate_w:.0f}x{plate_d:.0f}mm | "
            f"Layer: {ps.get('layer_height', '?')}mm | Filaments: {len(ps.get('filament_colour', []))}"
        )
        if ps.get("filament_colour"):
            fil_pairs = [
                f"{idx + 1}:{t}({c})"
                for idx, (t, c) in enumerate(zip(ps.get("filament_type", []), ps.get("filament_colour", [])))
            ]
            print("Filament Slots:", ", ".join(fil_pairs))

        m_root = ET.fromstring(z.read("3D/3dmodel.model").decode("utf-8"))
        print("\n[Project Metadata]")
        for m in m_root.findall(f"{{{NS_CORE}}}metadata"):
            key = m.attrib.get("name", "")
            val = unescape_bambu_html(m.text or "")
            preview = val if len(val) <= 110 else val[:110] + "..."
            if preview:
                print(f"  {key}: {preview}")

        aux_pics = [n for n in names if n.startswith("Auxiliaries/Model Pictures/")]
        if aux_pics:
            print("\n[Embedded Model Pictures]")
            for ap in aux_pics:
                print(f"  {ap} ({z.getinfo(ap).file_size / 1024:.1f} KB)")

        item_tr = {
            it.attrib["objectid"]: [float(v) for v in it.attrib["transform"].split()]
            for it in m_root.findall(f"{{{NS_CORE}}}build/{{{NS_CORE}}}item")
        }

        if "Metadata/model_settings.config" in names:
            ms_root = ET.fromstring(z.read("Metadata/model_settings.config").decode("utf-8"))
            obj_info = {}
            for o in ms_root.findall("object"):
                oid = o.attrib.get("id")
                omd = {m.attrib.get("key"): m.attrib.get("value") for m in o.findall("metadata") if "key" in m.attrib}
                parts = [
                    p.find("metadata[@key='name']").attrib.get("value", "")
                    for p in o.findall("part")
                    if p.find("metadata[@key='name']") is not None
                ]
                obj_info[oid] = (omd.get("name", ""), omd.get("extruder", "1"), parts)

            plates = ms_root.findall("plate")
            total_p = len(plates)
            print(f"\n[Plates ({total_p} total, grid cols={compute_bambu_cols(total_p)})]")
            for idx0, p in enumerate(plates):
                md = {m.attrib.get("key"): m.attrib.get("value") for m in p.findall("metadata") if "key" in m.attrib}
                pid = md.get("plater_id", str(idx0 + 1))
                pname = md.get("plater_name", "")
                insts = [
                    mi.find("metadata[@key='object_id']").attrib["value"]
                    for mi in p.findall("model_instance")
                    if mi.find("metadata[@key='object_id']") is not None
                ]
                ox, oy = compute_plate_origin(idx0, total_p, plate_w, plate_d)
                if insts:
                    lxs = [item_tr[oid][9] - ox for oid in insts if oid in item_tr]
                    lys = [item_tr[oid][10] - oy for oid in insts if oid in item_tr]
                    bounds = f"localX=[{min(lxs):.1f}..{max(lxs):.1f}], localY=[{min(lys):.1f}..{max(lys):.1f}]"
                else:
                    bounds = "EMPTY"
                print(f"  Plate {pid} ({pname!r}): {len(insts)} object(s) | {bounds}")
                for oid in insts[:6]:
                    oname, extr, parts = obj_info.get(oid, ("?", "?", []))
                    print(f"    - Obj {oid}: {oname!r} (extruder {extr}, {len(parts)} part(s): {parts[:6]})")
                if len(insts) > 6:
                    print(f"    ... +{len(insts) - 6} more object(s)")


def verify_3mf(zip_path: str) -> dict:
    with zipfile.ZipFile(zip_path, "r") as z:
        bad = z.testzip()
        if bad is not None:
            raise AssertionError(f"Corrupt ZIP member in {zip_path}: {bad}")
        names = set(z.namelist())

        for req in ["[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model", "Metadata/model_settings.config"]:
            if req not in names:
                raise AssertionError(f"Missing required 3MF file {req} in {zip_path}")

        ps_bytes = z.read("Metadata/project_settings.config") if "Metadata/project_settings.config" in names else b"{}"
        plate_w, plate_d = parse_plate_dimensions(ps_bytes)

        m_root = ET.fromstring(z.read("3D/3dmodel.model").decode("utf-8"))
        ms_root = ET.fromstring(z.read("Metadata/model_settings.config").decode("utf-8"))

        title_el = m_root.find(f"{{{NS_CORE}}}metadata[@name='Title']")
        title = title_el.text if title_el is not None else ""

        cover_el = m_root.find(f"{{{NS_CORE}}}metadata[@name='DesignerCover']")
        cover = (cover_el.text or "").strip() if cover_el is not None else ""
        if cover:
            expected_pic = f"Auxiliaries/Model Pictures/{cover}"
            if expected_pic not in names:
                raise AssertionError(f"DesignerCover {expected_pic!r} missing from archive")
            if "Auxiliaries/.thumbnails/thumbnail_3mf.png" not in names:
                raise AssertionError("Missing Auxiliaries/.thumbnails/thumbnail_3mf.png")

        for obj_el in m_root.findall(f"{{{NS_CORE}}}resources/{{{NS_CORE}}}object"):
            for comp in obj_el.findall(f"{{{NS_CORE}}}components/{{{NS_CORE}}}component"):
                sub_p = comp.attrib.get(f"{{{NS_PROD}}}path", "").lstrip("/")
                if sub_p and sub_p not in names:
                    raise AssertionError(f"Referenced sub-model {sub_p!r} missing from archive")

        item_tr = {
            it.attrib["objectid"]: [float(v) for v in it.attrib["transform"].split()]
            for it in m_root.findall(f"{{{NS_CORE}}}build/{{{NS_CORE}}}item")
        }

        plates = ms_root.findall("plate")
        n_plates = len(plates)
        plate_summaries = []
        for idx0, p in enumerate(plates):
            md = {m.attrib["key"]: m.attrib["value"] for m in p.findall("metadata") if "key" in m.attrib}
            pid = int(md["plater_id"])
            if pid != idx0 + 1:
                raise AssertionError(f"Non-sequential plater_id={pid} at index {idx0 + 1}")
            thumb = md.get("thumbnail_file", "")
            if thumb and thumb not in names:
                raise AssertionError(f"Missing plate thumbnail {thumb!r}")

            insts = [
                mi.find("metadata[@key='object_id']").attrib["value"]
                for mi in p.findall("model_instance")
                if mi.find("metadata[@key='object_id']") is not None
            ]
            if not insts:
                plate_summaries.append(f"P{pid}:{md.get('plater_name', '')}(empty)")
                continue

            ox, oy = compute_plate_origin(idx0, n_plates, plate_w, plate_d)
            local_xs = [item_tr[oid][9] - ox for oid in insts]
            local_ys = [item_tr[oid][10] - oy for oid in insts]
            margin = 5.0  # allow tiny wipe/skirt overhang near border
            if not all(-margin <= x <= plate_w + margin for x in local_xs):
                raise AssertionError(f"Plate {pid} object X out of bounds [0..{plate_w}]: {local_xs}")
            if not all(-margin <= y <= plate_d + margin for y in local_ys):
                raise AssertionError(f"Plate {pid} object Y out of bounds [0..{plate_d}]: {local_ys}")
            plate_summaries.append(
                f"P{pid}:{md.get('plater_name', '')}({len(insts)} objs, X=[{min(local_xs):.1f}..{max(local_xs):.1f}], Y=[{min(local_ys):.1f}..{max(local_ys):.1f}])"
            )

        return {
            "path": zip_path,
            "size_mb": os.path.getsize(zip_path) / (1024 * 1024),
            "title": title,
            "plates": plate_summaries,
        }


def build_updated_3mf(src_zip_path: str, dst_zip_path: str, target_spec: dict, base_dir: str = "."):
    """
    Build an updated (and optionally plate-filtered/reordered) Bambu Studio .3mf archive.
    """
    def resolve_path(p: str) -> str:
        return p if os.path.isabs(p) else os.path.normpath(os.path.join(base_dir, p))

    with zipfile.ZipFile(src_zip_path, "r") as zin:
        orig_entries = {name: zin.read(name) for name in zin.namelist()}

    ps_bytes = orig_entries.get("Metadata/project_settings.config", b"{}")
    plate_w, plate_d = parse_plate_dimensions(ps_bytes)

    ms_root = ET.fromstring(orig_entries["Metadata/model_settings.config"].decode("utf-8"))
    orig_plates_by_id = {}
    orig_plate_order = []
    for p in ms_root.findall("plate"):
        md = {m.attrib["key"]: m.attrib["value"] for m in p.findall("metadata") if "key" in m.attrib}
        pid = int(md["plater_id"])
        orig_plates_by_id[pid] = p
        orig_plate_order.append((pid, md.get("plater_name", "")))

    old_total_plates = len(orig_plates_by_id)

    # Determine target plate list: [{"source_plate": int, "name": str}, ...]
    raw_plates_spec = target_spec.get("plates")
    if raw_plates_spec:
        plates_plan = [(int(item["source_plate"]), item.get("name", "")) for item in raw_plates_spec]
    else:
        plates_plan = orig_plate_order

    new_total_plates = len(plates_plan)
    kept_obj_plate_map = {}
    kept_obj_ids_ordered = []
    new_plates_elements = []

    for new_idx_0, (old_pid, new_pname) in enumerate(plates_plan):
        if old_pid not in orig_plates_by_id:
            raise KeyError(f"source_plate={old_pid} does not exist in {src_zip_path}")
        new_pid = new_idx_0 + 1
        p_copy = ET.fromstring(ET.tostring(orig_plates_by_id[old_pid], encoding="unicode"))

        for m in p_copy.findall("metadata"):
            k = m.attrib.get("key")
            if k == "plater_id":
                m.set("value", str(new_pid))
            elif k == "plater_name" and new_pname is not None:
                m.set("value", new_pname)
            elif k == "thumbnail_file":
                m.set("value", f"Metadata/plate_{new_pid}.png")
            elif k == "thumbnail_no_light_file":
                m.set("value", f"Metadata/plate_no_light_{new_pid}.png")
            elif k == "top_file":
                m.set("value", f"Metadata/top_{new_pid}.png")
            elif k == "pick_file":
                m.set("value", f"Metadata/pick_{new_pid}.png")

        for mi in p_copy.findall("model_instance"):
            oid = mi.find("metadata[@key='object_id']").attrib["value"]
            kept_obj_plate_map[oid] = (old_pid - 1, new_idx_0)
            if oid not in kept_obj_ids_ordered:
                kept_obj_ids_ordered.append(oid)

        new_plates_elements.append(p_copy)

    kept_obj_set = set(kept_obj_ids_ordered)
    object_renames = target_spec.get("object_renames") or {}
    default_obj_rename = target_spec.get("default_object_name")

    # Prune & rename objects/sub-parts in Metadata/model_settings.config
    for o in list(ms_root.findall("object")):
        oid = o.attrib.get("id")
        if oid not in kept_obj_set:
            ms_root.remove(o)
            continue
        rename_cfg = object_renames.get(str(oid))
        if rename_cfg:
            if isinstance(rename_cfg, str):
                new_oname, part_names = rename_cfg, None
            else:
                new_oname = rename_cfg.get("name")
                part_names = rename_cfg.get("parts")
            nm_el = o.find("metadata[@key='name']")
            if nm_el is not None and new_oname:
                nm_el.set("value", new_oname)
            if part_names:
                for idx, part_el in enumerate(o.findall("part")):
                    if idx < len(part_names) and part_names[idx]:
                        pnm = part_el.find("metadata[@key='name']")
                        if pnm is not None:
                            pnm.set("value", part_names[idx])
        elif default_obj_rename:
            nm_el = o.find("metadata[@key='name']")
            if nm_el is not None:
                nm_el.set("value", default_obj_rename)

    for p in list(ms_root.findall("plate")):
        ms_root.remove(p)

    assemble_el = ms_root.find("assemble")
    if assemble_el is not None:
        for ai in list(assemble_el.findall("assemble_item")):
            if ai.attrib.get("object_id") not in kept_obj_set:
                assemble_el.remove(ai)
        insert_pos = list(ms_root).index(assemble_el)
        for offset_idx, p_el in enumerate(new_plates_elements):
            ms_root.insert(insert_pos + offset_idx, p_el)
    else:
        for p_el in new_plates_elements:
            ms_root.append(p_el)

    ET.indent(ms_root, space="  ")
    new_model_settings_bytes = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        + ET.tostring(ms_root, encoding="unicode")
        + "\n"
    ).encode("utf-8")

    # Update 3D/3dmodel.model
    ET.register_namespace("", NS_CORE)
    ET.register_namespace("BambuStudio", NS_BBL)
    ET.register_namespace("p", NS_PROD)
    m_root = ET.fromstring(orig_entries["3D/3dmodel.model"].decode("utf-8"))

    today_str = target_spec.get("modification_date") or datetime.date.today().isoformat()
    pictures_spec = target_spec.get("pictures") or []
    resolved_pictures = []
    for pic in pictures_spec:
        if isinstance(pic, str):
            src_p = resolve_path(pic)
            arc_name = os.path.splitext(os.path.basename(src_p))[0] + ".jpg"
        else:
            src_p = resolve_path(pic["src"])
            arc_name = pic.get("name") or (os.path.splitext(os.path.basename(src_p))[0] + ".jpg")
        resolved_pictures.append((arc_name, src_p))

    meta_updates = {"ModificationDate": today_str}
    for field_key, xml_tag, is_html in [
        ("title", "Title", False),
        ("description_html", "Description", True),
        ("designer", "Designer", False),
        ("designer_user_id", "DesignerUserId", False),
        ("license", "License", False),
        ("copyright", "Copyright", False),
        ("origin", "Origin", False),
        ("profile_title", "ProfileTitle", False),
        ("profile_description_html", "ProfileDescription", True),
    ]:
        if field_key in target_spec and target_spec[field_key] is not None:
            raw_val = str(target_spec[field_key])
            meta_updates[xml_tag] = escape_bambu_html(raw_val) if is_html else raw_val

    if resolved_pictures:
        cover_filename = resolved_pictures[0][0]
        meta_updates["DesignerCover"] = cover_filename
        meta_updates["ProfileCover"] = cover_filename
        meta_updates["Thumbnail_Middle"] = "/Auxiliaries/.thumbnails/thumbnail_middle.png"
        meta_updates["Thumbnail_Small"] = "/Auxiliaries/.thumbnails/thumbnail_small.png"

    existing_meta = {m.attrib.get("name"): m for m in m_root.findall(f"{{{NS_CORE}}}metadata")}
    for k, v in meta_updates.items():
        if k in existing_meta:
            existing_meta[k].text = v
        else:
            new_m = ET.Element(f"{{{NS_CORE}}}metadata", {"name": k})
            new_m.text = v
            m_root.insert(0, new_m)

    res_el = m_root.find(f"{{{NS_CORE}}}resources")
    referenced_submodel_paths = []
    for obj_el in list(res_el.findall(f"{{{NS_CORE}}}object")):
        oid = obj_el.attrib.get("id")
        if oid not in kept_obj_set:
            res_el.remove(obj_el)
            continue
        for comp in obj_el.findall(f"{{{NS_CORE}}}components/{{{NS_CORE}}}component"):
            p_path = comp.attrib.get(f"{{{NS_PROD}}}path")
            if p_path and p_path not in referenced_submodel_paths:
                referenced_submodel_paths.append(p_path)

    build_el = m_root.find(f"{{{NS_CORE}}}build")
    for item_el in list(build_el.findall(f"{{{NS_CORE}}}item")):
        oid = item_el.attrib.get("objectid")
        if oid not in kept_obj_set:
            build_el.remove(item_el)
            continue
        old_i0, new_i0 = kept_obj_plate_map[oid]
        old_ox, old_oy = compute_plate_origin(old_i0, old_total_plates, plate_w, plate_d)
        new_ox, new_oy = compute_plate_origin(new_i0, new_total_plates, plate_w, plate_d)
        tr = [float(v) for v in item_el.attrib["transform"].split()]
        tr[9] = tr[9] - old_ox + new_ox
        tr[10] = tr[10] - old_oy + new_oy
        item_el.set("transform", " ".join(f"{v:.8g}" for v in tr))

    ET.indent(m_root, space=" ")
    new_3dmodel_bytes = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        + ET.tostring(m_root, encoding="unicode")
        + "\n"
    ).encode("utf-8")

    # Rebuild 3D/_rels/3dmodel.model.rels for kept sub-models only
    rels_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
    ]
    for idx, sub_path in enumerate(referenced_submodel_paths, start=1):
        rels_lines.append(
            f' <Relationship Target="{sub_path}" Id="rel-{idx}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
        )
    rels_lines.append("</Relationships>\n")
    new_model_rels_bytes = "\n".join(rels_lines).encode("utf-8")

    # Root _rels/.rels
    if resolved_pictures or "Auxiliaries/.thumbnails/thumbnail_3mf.png" in orig_entries:
        thumb_main = "/Auxiliaries/.thumbnails/thumbnail_3mf.png"
        thumb_mid = "/Auxiliaries/.thumbnails/thumbnail_middle.png"
        thumb_sml = "/Auxiliaries/.thumbnails/thumbnail_small.png"
    else:
        thumb_main = "/Metadata/plate_1.png"
        thumb_mid = "/Metadata/plate_1.png"
        thumb_sml = "/Metadata/plate_1_small.png"

    new_root_rels_bytes = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
        f' <Relationship Target="{thumb_main}" Id="rel-2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"/>\n'
        f' <Relationship Target="{thumb_mid}" Id="rel-4" Type="http://schemas.bambulab.com/package/2021/cover-thumbnail-middle"/>\n'
        f' <Relationship Target="{thumb_sml}" Id="rel-5" Type="http://schemas.bambulab.com/package/2021/cover-thumbnail-small"/>\n'
        '</Relationships>\n'
    ).encode("utf-8")

    new_content_types_bytes = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
        ' <Default Extension="png" ContentType="image/png"/>\n'
        ' <Default Extension="jpg" ContentType="image/jpeg"/>\n'
        ' <Default Extension="jpeg" ContentType="image/jpeg"/>\n'
        ' <Default Extension="gcode" ContentType="text/x.gcode"/>\n'
        '</Types>\n'
    ).encode("utf-8")

    cut_lines = ['<?xml version="1.0" encoding="utf-8"?>', "<objects>"]
    for idx in range(1, len(kept_obj_ids_ordered) + 1):
        cut_lines.append(f' <object id="{idx}">')
        cut_lines.append('  <cut_id id="0" check_sum="1" connectors_cnt="0"/>')
        cut_lines.append(" </object>")
    cut_lines.append("</objects>\n")
    new_cut_info_bytes = "\n".join(cut_lines).encode("utf-8")

    fil_seq = {
        f"plate_{i}": {"nozzle_sequence": [], "optimal_assignment": [], "sequence": []}
        for i in range(1, new_total_plates + 1)
    }
    new_fil_seq_bytes = json.dumps(fil_seq).encode("utf-8")

    out_entries = {
        "[Content_Types].xml": new_content_types_bytes,
        "_rels/.rels": new_root_rels_bytes,
        "3D/3dmodel.model": new_3dmodel_bytes,
        "3D/_rels/3dmodel.model.rels": new_model_rels_bytes,
        "Metadata/model_settings.config": new_model_settings_bytes,
        "Metadata/cut_information.xml": new_cut_info_bytes,
        "Metadata/filament_sequence.json": new_fil_seq_bytes,
    }
    if "Metadata/project_settings.config" in orig_entries:
        out_entries["Metadata/project_settings.config"] = orig_entries["Metadata/project_settings.config"]
    if "Metadata/slice_info.config" in orig_entries:
        out_entries["Metadata/slice_info.config"] = orig_entries["Metadata/slice_info.config"]

    for sub_path in referenced_submodel_paths:
        rel_path = sub_path.lstrip("/")
        if rel_path in orig_entries:
            out_entries[rel_path] = orig_entries[rel_path]
        else:
            # Handle inline 3dmodel meshes if a file does not split 3D/Objects
            pass

    for new_idx_0, (old_pid, _) in enumerate(plates_plan):
        new_pid = new_idx_0 + 1
        for pat_old, pat_new in [
            (f"Metadata/plate_{old_pid}.png", f"Metadata/plate_{new_pid}.png"),
            (f"Metadata/plate_{old_pid}_small.png", f"Metadata/plate_{new_pid}_small.png"),
            (f"Metadata/plate_no_light_{old_pid}.png", f"Metadata/plate_no_light_{new_pid}.png"),
            (f"Metadata/top_{old_pid}.png", f"Metadata/top_{new_pid}.png"),
            (f"Metadata/pick_{old_pid}.png", f"Metadata/pick_{new_pid}.png"),
        ]:
            if pat_old in orig_entries:
                out_entries[pat_new] = orig_entries[pat_old]

    if resolved_pictures:
        cover_arcname, cover_src = resolved_pictures[0]
        for pic_arcname, pic_src in resolved_pictures:
            out_entries[f"Auxiliaries/Model Pictures/{pic_arcname}"] = make_clean_jpg_bytes(pic_src)
        out_entries[f"Auxiliaries/Profile Pictures/{cover_arcname}"] = make_clean_jpg_bytes(cover_src)
        thumb_512 = make_square_png_bytes(cover_src, 512)
        thumb_128 = make_square_png_bytes(cover_src, 128)
        out_entries["Auxiliaries/.thumbnails/thumbnail_3mf.png"] = thumb_512
        out_entries["Auxiliaries/.thumbnails/thumbnail_middle.png"] = thumb_512
        out_entries["Auxiliaries/.thumbnails/thumbnail_small.png"] = thumb_128
    else:
        # Preserve existing Auxiliaries/* when no new pictures list was supplied
        for k, v in orig_entries.items():
            if k.startswith("Auxiliaries/"):
                out_entries[k] = v

    os.makedirs(os.path.dirname(os.path.abspath(dst_zip_path)), exist_ok=True)
    tmp_out = dst_zip_path + ".tmp"
    with zipfile.ZipFile(tmp_out, "w") as zout:
        for arcname, data in out_entries.items():
            ext = os.path.splitext(arcname)[1].lower()
            comp = zipfile.ZIP_STORED if ext in (".png", ".jpg", ".jpeg") else zipfile.ZIP_DEFLATED
            zout.writestr(zipfile.ZipInfo(arcname), data, compress_type=comp)
    os.replace(tmp_out, dst_zip_path)


def export_manifest_from_3mf(src_path: str, out_json_path: str):
    with zipfile.ZipFile(src_path, "r") as z:
        m_root = ET.fromstring(z.read("3D/3dmodel.model").decode("utf-8"))
        ms_root = ET.fromstring(z.read("Metadata/model_settings.config").decode("utf-8"))

        meta = {
            m.attrib.get("name", ""): unescape_bambu_html(m.text or "")
            for m in m_root.findall(f"{{{NS_CORE}}}metadata")
        }
        plates = []
        for p in ms_root.findall("plate"):
            md = {m.attrib.get("key"): m.attrib.get("value") for m in p.findall("metadata") if "key" in m.attrib}
            plates.append({"source_plate": int(md["plater_id"]), "name": md.get("plater_name", "")})

        obj_renames = {}
        for o in ms_root.findall("object"):
            oid = o.attrib.get("id")
            nm_el = o.find("metadata[@key='name']")
            oname = nm_el.attrib.get("value", "") if nm_el is not None else ""
            parts = [
                pt.find("metadata[@key='name']").attrib.get("value", "")
                for pt in o.findall("part")
                if pt.find("metadata[@key='name']") is not None
            ]
            obj_renames[oid] = {"name": oname, "parts": parts} if len(parts) > 1 else oname

    manifest = {
        "targets": [
            {
                "source_3mf": os.path.abspath(src_path),
                "output_3mf": os.path.abspath(src_path),
                "title": meta.get("Title", ""),
                "profile_title": meta.get("ProfileTitle", ""),
                "license": meta.get("License", "CC License"),
                "designer": meta.get("Designer", ""),
                "description_html": meta.get("Description", "<p>Project description...</p>"),
                "profile_description_html": meta.get("ProfileDescription", "<p>Print profile settings...</p>"),
                "plates": plates,
                "pictures": [],
                "object_renames": obj_renames,
            }
        ]
    }
    os.makedirs(os.path.dirname(os.path.abspath(out_json_path)), exist_ok=True)
    with open(out_json_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    print(f"Wrote manifest template: {out_json_path}")


def run_update_from_config(config_path: str, backup_dir: str = None):
    abs_cfg = os.path.abspath(config_path)
    base_dir = os.path.dirname(abs_cfg)
    with open(abs_cfg, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    targets = cfg.get("targets") if "targets" in cfg else [cfg]
    for target in targets:
        src_3mf = target["source_3mf"]
        if not os.path.isabs(src_3mf):
            src_3mf = os.path.normpath(os.path.join(base_dir, src_3mf))
        out_3mf = target.get("output_3mf") or src_3mf
        if not os.path.isabs(out_3mf):
            out_3mf = os.path.normpath(os.path.join(base_dir, out_3mf))

        if backup_dir and os.path.abspath(src_3mf) == os.path.abspath(out_3mf):
            os.makedirs(backup_dir, exist_ok=True)
            bak_path = os.path.join(backup_dir, os.path.basename(src_3mf))
            if not os.path.exists(bak_path):
                shutil.copy2(src_3mf, bak_path)
            src_3mf = bak_path

        # If writing in-place without backup_dir, read into memory safely first (build_updated_3mf reads all entries upfront)
        build_updated_3mf(src_3mf, out_3mf, target, base_dir=base_dir)
        res = verify_3mf(out_3mf)
        print(
            f"PASS {os.path.basename(res['path'])} ({res['size_mb']:.2f} MB) | "
            f"Title={res['title']!r} | {' | '.join(res['plates'])}"
        )


def main():
    parser = argparse.ArgumentParser(
        description="Inspect, split, rename, and populate Bambu Studio / MakerWorld .3mf project files."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_insp = sub.add_parser("inspect", help="Inspect plates, objects, filament slots, and metadata inside .3mf file(s)")
    p_insp.add_argument("files", nargs="+", help="Path(s) to .3mf archive(s)")

    p_ver = sub.add_parser("verify", help="Validate ZIP integrity, XML/JSON references, and on-plate XY coordinates")
    p_ver.add_argument("files", nargs="+", help="Path(s) to .3mf archive(s)")

    p_exp = sub.add_parser("export-manifest", help="Generate a JSON manifest template from an existing .3mf")
    p_exp.add_argument("file", help="Source .3mf file")
    p_exp.add_argument("-o", "--output", required=True, help="Output .json manifest path")

    p_upd = sub.add_parser("update", help="Update/split .3mf project(s) from a JSON manifest")
    p_upd.add_argument("-c", "--config", required=True, help="JSON manifest file path")
    p_upd.add_argument("--backup-dir", help="Optional backup folder when updating source_3mf in-place")

    args = parser.parse_args()
    if args.cmd == "inspect":
        for idx, fp in enumerate(args.files):
            if idx > 0:
                print()
            inspect_3mf(fp)
    elif args.cmd == "verify":
        for fp in args.files:
            res = verify_3mf(fp)
            print(
                f"PASS {os.path.basename(res['path'])} ({res['size_mb']:.2f} MB) | "
                f"Title={res['title']!r} | {' | '.join(res['plates'])}"
            )
    elif args.cmd == "export-manifest":
        export_manifest_from_3mf(args.file, args.output)
    elif args.cmd == "update":
        run_update_from_config(args.config, backup_dir=args.backup_dir)


if __name__ == "__main__":
    main()
