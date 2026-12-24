#!/usr/bin/env python3
"""
Pack one or more millimeter STLs into a native Bambu Studio (.3mf) project file
with unit="millimeter", 256x256 mm bed centering, AMS extruder assignments,
filament colors, and print profile metadata.

Usage:
  python3 tools/pack-ams-3mf.py --config spec.json -o output.3mf
  python3 tools/pack-ams-3mf.py --stl part.stl --name MyPart --color "#B9D5E4" -o output.3mf
"""
import argparse
import json
import struct
import xml.sax.saxutils as sax
import zipfile
from pathlib import Path


def build_project_settings(
    color_list,
    type_list,
    layer_height: str,
    nozzle: str,
    walls: str,
    infill: str,
    supports: bool,
    spiral_mode: bool = False,
    line_width: str = None,
    bottom_layers: int = None,
    top_layers: int = None,
):
    n = max(1, len(color_list))
    nozzle_str = str(nozzle or "0.4")
    return {
        "printer_model": "Bambu Lab X1 Carbon",
        "printer_settings_id": f"Bambu Lab X1 Carbon {nozzle_str} nozzle",
        "print_settings_id": "0.20mm Standard @BBL X1C",
        "layer_height": str(layer_height),
        "initial_layer_print_height": str(layer_height),
        "nozzle_diameter": [nozzle_str],
        "outer_wall_line_width": str(line_width or "0.42"),
        "initial_layer_infill_line_width": "0.5",
        "line_width": str(line_width or "0.42"),
        "wall_generator": "arachne",
        "wall_loops": str(walls),
        "sparse_infill_density": str(infill),
        "enable_support": "1" if supports else "0",
        "enable_prime_tower": "1" if n > 1 else "0",
        "spiral_mode": "1" if spiral_mode else "0",
        "bottom_shell_layers": str(bottom_layers if bottom_layers is not None else 3),
        "top_shell_layers": str(top_layers if top_layers is not None else 5),
        "filament_colour": color_list,
        "filament_type": type_list,
        "printable_area": ["0x0", "256x0", "256x256", "0x256"],
    }


def read_stl(path: Path):
    data = path.read_bytes()
    verts = []
    vert_map = {}
    tris = []
    min_pt = [float("inf")] * 3
    max_pt = [float("-inf")] * 3

    def add_vert(x, y, z):
        key = (round(x, 5), round(y, 5), round(z, 5))
        idx = vert_map.get(key)
        if idx is None:
            idx = len(verts)
            vert_map[key] = idx
            verts.append(key)
            for a in range(3):
                if key[a] < min_pt[a]:
                    min_pt[a] = key[a]
                if key[a] > max_pt[a]:
                    max_pt[a] = key[a]
        return idx

    # Detect binary vs ASCII STL reliably
    is_binary = False
    if len(data) >= 84:
        tri_count = struct.unpack_from("<I", data, 80)[0]
        if 84 + tri_count * 50 == len(data):
            is_binary = True

    if is_binary:
        tri_count = struct.unpack_from("<I", data, 80)[0]
        for i in range(tri_count):
            base = 84 + i * 50
            v_indices = []
            for v in range(3):
                x, y, z = struct.unpack_from("<fff", data, base + 12 + v * 12)
                v_indices.append(add_vert(x, y, z))
            tris.append(tuple(v_indices))
    else:
        cur = []
        for line in data.decode("utf-8", errors="ignore").splitlines():
            s = line.strip()
            if s.startswith("vertex "):
                parts = s.split()
                cur.append(add_vert(float(parts[1]), float(parts[2]), float(parts[3])))
                if len(cur) == 3:
                    tris.append(tuple(cur))
                    cur = []

    return verts, tris, min_pt, max_pt


def pack_bambu_3mf(
    parts,
    out_3mf: Path,
    obj_name: str,
    plate_name: str,
    title: str,
    desc: str,
    layer_height: str = "0.2",
    nozzle: str = "0.4",
    walls: str = "3",
    infill: str = "15%",
    supports: bool = False,
    spiral_mode: bool = False,
    line_width: str = None,
    bottom_layers: int = None,
    top_layers: int = None,
):
    meshes = []
    g_min = [float("inf")] * 3
    g_max = [float("-inf")] * 3
    filament_colors = {}

    for part in parts:
        stl_path = Path(part["stl"])
        if not stl_path.exists():
            continue
        verts, tris, mn, mx = read_stl(stl_path)
        if not tris:
            continue
        extruder = int(part.get("extruder", 1))
        color = part.get("color", "#D9E6F2")
        filament_colors[extruder] = color
        meshes.append((len(meshes) + 1, part.get("name", stl_path.stem), extruder, verts, tris))
        for a in range(3):
            g_min[a] = min(g_min[a], mn[a])
            g_max[a] = max(g_max[a], mx[a])

    if not meshes:
        raise RuntimeError("No non-empty STL meshes provided to pack-ams-3mf.py")

    max_ext = max(filament_colors.keys(), default=1)
    color_list = [filament_colors.get(i, "#CCCCCC") for i in range(1, max_ext + 1)]
    type_list = ["PLA"] * len(color_list)

    cx = (g_min[0] + g_max[0]) / 2.0
    cy = (g_min[1] + g_max[1]) / 2.0
    tx, ty, tz = 128.0 - cx, 128.0 - cy, -g_min[2]

    obj_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06">',
        ' <resources>',
    ]
    for pid, _, _, verts, tris in meshes:
        obj_lines.extend([
            f'  <object id="{pid}" type="model">',
            '   <mesh>',
            '    <vertices>',
            *[f'     <vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}"/>' for x, y, z in verts],
            '    </vertices>',
            '    <triangles>',
            *[f'     <triangle v1="{v1}" v2="{v2}" v3="{v3}"/>' for v1, v2, v3 in tris],
            '    </triangles>',
            '   </mesh>',
            '  </object>',
        ])
    obj_lines.extend([' </resources>', ' <build/>', '</model>'])
    sub_model_xml = "\n".join(obj_lines) + "\n"

    root_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">',
        ' <metadata name="Application">BambuStudio-02.09.02.65</metadata>',
        ' <metadata name="BambuStudio:3mfVersion">1</metadata>',
        f' <metadata name="Title">{sax.escape(title)}</metadata>',
        f' <metadata name="Description">{sax.escape(desc)}</metadata>',
        ' <resources>',
        '  <object id="10" type="model">',
        '   <components>',
        *[f'    <component p:path="/3D/Objects/object_1.model" objectid="{pid}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>' for pid, _, _, _, _ in meshes],
        '   </components>',
        '  </object>',
        ' </resources>',
        ' <build>',
        f'  <item objectid="10" transform="1 0 0 0 1 0 0 0 1 {tx:.5f} {ty:.5f} {tz:.5f}" printable="1"/>',
        ' </build>',
        '</model>',
    ]
    root_model_xml = "\n".join(root_lines) + "\n"

    ms_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<config>',
        '  <object id="10">',
        f'    <metadata key="name" value="{sax.escape(obj_name)}"/>',
        '    <metadata key="extruder" value="1"/>',
    ]
    for pid, part_name, extruder, _, _ in meshes:
        ms_lines.extend([
            f'    <part id="{pid}" subtype="normal_part">',
            f'      <metadata key="name" value="{sax.escape(part_name)}"/>',
            '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>',
            f'      <metadata key="extruder" value="{extruder}"/>',
            '      <mesh_stat edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>',
            '    </part>',
        ])
    ms_lines.extend([
        '  </object>',
        '  <plate>',
        '    <metadata key="plater_id" value="1"/>',
        f'    <metadata key="plater_name" value="{sax.escape(plate_name)}"/>',
        '    <metadata key="locked" value="false"/>',
        '    <model_instance>',
        '      <metadata key="object_id" value="10"/>',
        '      <metadata key="instance_id" value="0"/>',
        '      <metadata key="identify_id" value="10"/>',
        '    </model_instance>',
        '  </plate>',
        '  <assemble>',
        f'    <assemble_item object_id="10" instance_id="0" transform="1 0 0 0 1 0 0 0 1 {tx:.5f} {ty:.5f} {tz:.5f}" offset="0 0 0"/>',
        '  </assemble>',
        '</config>',
    ])
    model_settings_xml = "\n".join(ms_lines) + "\n"

    project_settings = build_project_settings(
        color_list=color_list,
        type_list=type_list,
        layer_height=layer_height,
        nozzle=nozzle,
        walls=walls,
        infill=infill,
        supports=supports,
        spiral_mode=spiral_mode,
        line_width=line_width,
        bottom_layers=bottom_layers,
        top_layers=top_layers,
    )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
        ' <Default Extension="config" ContentType="text/xml"/>\n'
        '</Types>\n'
    )
    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
        '</Relationships>\n'
    )
    model_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        ' <Relationship Target="/3D/Objects/object_1.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
        '</Relationships>\n'
    )

    out_3mf.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_3mf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("3D/3dmodel.model", root_model_xml)
        zf.writestr("3D/_rels/3dmodel.model.rels", model_rels_xml)
        zf.writestr("3D/Objects/object_1.model", sub_model_xml)
        zf.writestr("Metadata/model_settings.config", model_settings_xml)
        zf.writestr("Metadata/project_settings.config", json.dumps(project_settings, indent=2) + "\n")

    total_tris = sum(len(t) for _, _, _, _, t in meshes)
    sx, sy, sz = g_max[0] - g_min[0], g_max[1] - g_min[1], g_max[2] - g_min[2]
    print(f"PACKED 3MF: {out_3mf.name} ({len(meshes)} part(s), {total_tris} tris, {sx:.1f}x{sy:.1f}x{sz:.2f} mm)")


def main():
    ap = argparse.ArgumentParser(description="Pack millimeter STL(s) into a Bambu Studio AMS .3mf")
    ap.add_argument("--config", help="JSON config file with parts & metadata")
    ap.add_argument("--stl", help="Single STL path (alternative to --config)")
    ap.add_argument("--name", default="Model", help="Object/part name")
    ap.add_argument("--color", default="#B9D5E4", help="Filament hex color")
    ap.add_argument("--title", default=None)
    ap.add_argument("--desc", default="")
    ap.add_argument("-o", "--out", required=True, help="Output .3mf path")
    args = ap.parse_args()

    if args.config:
        cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
        pack_bambu_3mf(
            parts=cfg["parts"],
            out_3mf=Path(args.out),
            obj_name=cfg.get("obj_name", args.name),
            plate_name=cfg.get("plate_name", cfg.get("obj_name", args.name)),
            title=cfg.get("title", args.name),
            desc=cfg.get("desc", ""),
            layer_height=cfg.get("layer_height", "0.2"),
            nozzle=cfg.get("nozzle", "0.4"),
            walls=cfg.get("walls", "3"),
            infill=cfg.get("infill", "15%"),
            supports=bool(cfg.get("supports", False)),
            spiral_mode=bool(cfg.get("spiral_mode", False)),
            line_width=cfg.get("line_width"),
            bottom_layers=cfg.get("bottom_layers"),
            top_layers=cfg.get("top_layers"),
        )
    elif args.stl:
        pack_bambu_3mf(
            parts=[{"stl": args.stl, "name": args.name, "extruder": 1, "color": args.color}],
            out_3mf=Path(args.out),
            obj_name=args.name,
            plate_name=args.name,
            title=args.title or args.name,
            desc=args.desc,
        )
    else:
        ap.error("Provide either --config or --stl")


if __name__ == "__main__":
    main()
