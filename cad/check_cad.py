"""Verify the Radxa Dragon Q6A mechanical model with KiCad 10 installed."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
import math
import re
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import ZipFile

from step_values import compact_step


ROOT = Path(__file__).resolve().parent
BOARD = ROOT / "kicad" / "Radxa_Dragon_Q6A_V1_21.kicad_pcb"
COMPACT = ROOT / "step" / "Radxa_Dragon_Q6A_V1_21_Compact.step"
STOCK = "${KICAD10_3DMODEL_DIR}/"
LOCAL = "${KIPRJMOD}/../step/components/"
MODEL = re.compile(r'\(model\s+"([^"]+)"')
# Substrate, pad, barrel and wordmark solids, mask, legend, front and rear components.
SOLIDS = 1 + 4060 + 3 + 137 + 1769
# Footprint, face, X and Y in the module frame (mm), KiCad rotation and land count.
DATUMS = {
    "H3": ("M2_Post", "F", 12.3393, 12.1592, 0, 1),
    "J1": ("Storage_34_30", "B", 40.991, 23.031, 0, 64),
    "J2": ("USB_A_Dual_2", "F", 79.022, 8.404, 0, 12),
    "J3": ("RJ45", "F", 77.667, 45.769, 0, 22),
    "J4": ("IPEX_2", "F", 1.738, 31.9, 0, 3),
    "J5": ("USB_A_Dual_3", "F", 79.022, 27.244, 0, 17),
    "J7": ("Camera_FPC15", "B", 47.798, 52.644, 0, 17),
    "J8": ("USB_C", "F", 11.2, 2.5, 0, 18),
    "J9": ("IPEX", "F", 1.738, 25.369, 0, 3),
    "J10": ("LCD_FPC39", "B", 5.456, 42.233, 0, 41),
    "J11": ("RTC_2", "B", 82.36, 26.888, 0, 4),
    "J12": ("PoE", "F", 61.5518, 46.3692, 0, 4),
    "J13": ("M2_M", "F", 12.339, 41.978, 0, 71),
    "J14": ("Camera_FPC31", "B", 4.719, 13.858, 0, 33),
    "J15": ("HDMI_A", "F", 32.05, 3.74, 0, 23),
    "J16": ("Camera_FPC15", "B", 26.563, 52.644, 0, 17),
    "J17": ("Audio_35", "F", 54.018, 5.6, 0, 8),
    "J18": ("Mic_FPC23", "B", 45.163, 3.43, 0, 25),
    "J20": ("GPIO40_SMD", "F", 32.571, 52.23, 0, 40),
    "J21": ("Power_3", "F", 20.1341, 2.2647, 0, 3),
    "MH1": ("Mount", "F", 3.5318, 3.4991, 0, 1),
    "MH2": ("Mount", "F", 61.5318, 3.4991, 0, 1),
    "MH3": ("Mount", "F", 61.5318, 52.4991, 0, 1),
    "MH4": ("Mount", "F", 3.5318, 52.4991, 0, 1),
    "SW1": ("EDL", "F", 66.898, 1.495, 0, 7),
    "SW2": ("Power", "F", 1.471, 19.068, 0, 7),
    "U1": ("QCS6490", "F", 44.873, 35.033, 0, 0),
    "U2": ("LPDDR5", "F", 45.871, 20.546, 0, 0),
    "U22": ("MicroSD", "B", 6.225, 28.573, 0, 18),
}


def check_datum(ref, name, side, body):
    """Compare fitted placement and pad count with the V1.21 reference."""
    at = re.search(r"\(at ([^)]*)\)", body)[1].split()
    x, y = map(float, at[:2])
    rotation = float(at[2]) if len(at) == 3 else 0
    actual = (name.removeprefix("Q6A:"), side, round(x - 104, 4),
              round(132 - y, 4), rotation, body.count('(pad "'))
    if actual != DATUMS[ref]:
        raise ValueError(f"Check {ref} against the V1.21 drawing. Found {actual}")
    if name == "Q6A:Mount" and "(drill 3.5)" not in body:
        raise ValueError(f"Check the modelled mounting bore at {ref}")


PAD = re.compile(r'\(pad "[^"]*" (\w+) \w+\s+\(at ([^)]*)\)')
DXF_HASH = "e4c5f022013c3b4c07fb2b4ee7ea850201532eecce2813c6f390ad8e013ad8e8"


def land_centres(body, side, ref):
    """Project the already flipped KiCad pads into a common bottom-left frame."""
    x, y, *angle = map(float, re.search(r"\(at ([^)]*)\)", body)[1].split())
    theta = math.radians(angle[0] if angle else 0)
    c, s = math.cos(theta), math.sin(theta)
    for kind, at in PAD.findall(body):
        u, v = map(float, at.split()[:2])
        centre = (x - 104 + c*u + s*v, 132 - y + s*u - c*v)
        yield side, centre, ref
        if kind in {"thru_hole", "np_thru_hole"} and not ref.startswith("MH"):
            yield "B" if side == "F" else "F", centre, ref


def dxf_centres(data, layer):
    """Read the vendor's closed land polylines and circles from ASCII DXF."""
    lines = iter(data.decode("latin-1").splitlines())
    entity, fields = None, {}
    for code, value in zip(lines, lines):
        code = code.strip()
        if code == "0":
            if entity in ("LWPOLYLINE", "CIRCLE") and fields.get("8") == [layer]:
                def centre(key):
                    values = list(map(float, fields[key]))
                    return (min(values) + max(values)) / 2

                yield centre("10") - 58.67908, centre("20") - 27.464766
            entity, fields = value.strip(), {}
        elif code in {"8", "10", "20"}:
            fields.setdefault(code, []).append(value.strip())


def check_dxf(path, lands):
    """Require one distinct KiCad centre for each PIN_TOP and PIN_BOTTOM entity."""
    if sha256(path.read_bytes()).hexdigest() != DXF_HASH:
        raise ValueError("Expected the original Radxa Q6A V1.21 2D DXF archive.")
    with ZipFile(path) as archive:
        for side, face, expected in (("F", "top", 2016), ("B", "bottom", 1957)):
            filename, = [f for f in archive.namelist() if f.endswith(f"_{face}_v1.21.dxf")]
            centres = dxf_centres(archive.read(filename), "PIN_" + face.upper())
            remaining = {i: p for i, (layer, p, ref) in enumerate(lands)
                         if layer == side and ref not in {"J18", "U13", "C644"}
                         and not ref.startswith("MH")}
            worst, count = 0, 0
            for point in centres:
                distance, key = min((math.dist(point, p), i) for i, p in remaining.items())
                if distance > 0.001:
                    raise ValueError(f"No matching {face} land at {point}")
                remaining.pop(key)
                worst = max(worst, distance)
                count += 1
            if count != expected or remaining:
                raise ValueError(f"Check the {face} DXF land count.")
            print(f"{face} matched {count} centres within {worst:.7f} mm.")


def check_artwork(source):
    """Check the photographed legends, rear orientation and separate copper wordmark."""
    for side in "FB":
        if not re.search(rf'\(layer "{side}\.SilkS"\s+\(type "[^"]+"\)\s+\(color "Black"\)', source):
            raise ValueError(f"Check the {side} silkscreen colour.")
    polygons = re.findall(r'\(gr_poly\s+.*?\(layer "([^"]+)"\)', source, re.S)
    if Counter(polygons) != {"F.Cu": 5, "F.Mask": 5, "F.SilkS": 23, "B.SilkS": 20}:
        raise ValueError("Check the Radxa wordmark and silkscreen graphics.")

    expected = {
        "F": ["WIFI", "BT", "BT", "PWR", "PWR IN", "12V", "GND", "PWER", "HDMI",
              "HP", "EDL", "USB", "USB", "ETH", "POE", "Dragon Q6A V1.21"],
        "B": ["RTC", "CAM 3", "CAM 2", "LCD", "TF CARD", "CAM 1", "EMMC", "UFS", "TS"],
    }
    texts = re.findall(r'\(gr_text\s+"([^"]+)"([^"]*?\(layer "([FB])\.SilkS"\).*?)\n\t\)',
                       source, re.S)
    for side, labels in expected.items():
        found = Counter(name for name, body, layer in texts if layer == side)
        if found != Counter(labels):
            raise ValueError(f"Check {side} silkscreen text against the V1.21 photographs.")
    for name, body, side in texts:
        if ("(justify mirror)" in body) != (side == "B"):
            raise ValueError(f"Check silkscreen orientation for {name}.")


def board_models():
    """Compare embedded models with the land pattern library and count fitted parts."""
    source = BOARD.read_text(encoding="utf-8")
    if "(grid_origin 104 132)" not in source or "(thickness 1.6)" not in source:
        raise ValueError("Check board thickness and STEP grid origin.")
    check_artwork(source)
    library = {"Q6A:" + path.stem: MODEL.findall(path.read_text(encoding="utf-8"))
               for path in (BOARD.parent / "Q6A.pretty").glob("*.kicad_mod")}
    fields = re.split(r'\(footprint\s+"([^"]+)"', source)[1:]
    if len(library) != 100 or len(fields) != 2 * 1320 or set(fields[::2]) != set(library):
        raise ValueError("Check the V1.21 placements and Q6A.pretty footprints.")
    models, lands = {}, []
    n_pads = 0
    seen, dnp, local = set(), set(), set()
    sides = Counter()
    for name, body in zip(fields[::2], fields[1::2]):
        ref = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', body)[1]
        paths = MODEL.findall(body)
        if ref in seen or paths != library[name]:
            raise ValueError(f"Check the placement and footprint of {ref}")
        seen.add(ref)
        side = re.search(r'\(layer "([FB])\.Cu"\)', body)[1]
        if ref == "J18" and (paths != [LOCAL + "Mic_FPC23.step"] or
                             not re.search(r"\(rotate\s+\(xyz 0 0 90\)", body)):
            raise ValueError("J18 must face the board edge.")
        if ref in DATUMS:
            check_datum(ref, name, side, body)
        lands.extend(land_centres(body, side, ref))
        n_pads += body.count('(pad "')
        if name.startswith(("Q6A:Mount", "Q6A:Test_", "Q6A:Unassigned_")) and not paths:
            continue
        if len(paths) != 1 or not paths[0].startswith((STOCK, LOCAL)):
            raise ValueError(f"Check the model for {ref}")
        if paths[0].startswith(LOCAL):
            local.add(paths[0][len(LOCAL):])
        if re.search(r"\(attr\b[^)]*\bdnp\b", body):
            dnp.add(ref)
            continue
        sides[side] += 1
        models[ref] = paths[0]

    if not DATUMS.keys() <= seen or DATUMS.keys() & dnp != {"J18"}:
        raise ValueError("Missing or unpopulated mechanical reference.")
    if n_pads != 3937 or len(lands) - n_pads != 79:
        raise ValueError("Check front, rear and shared through-hole lands.")
    if sides != {"F": 532, "B": 611} or len(dnp) != 91 or not {"J18", "J19"} <= dnp:
        raise ValueError("Check population and DNP flags.")
    stock = [p for p in models.values() if p.startswith(STOCK)]
    local_fitted = {p for p in models.values() if p.startswith(LOCAL)}
    if (len(stock), len(set(stock)), len(local_fitted), len(local)) != (1016, 22, 53, 56):
        raise ValueError("Check the standard and local model counts.")
    if models["J7"] != models["J16"] or models["J4"] != models["J9"]:
        raise ValueError("Check the camera and antenna body references.")
    if local != {p.name for p in (ROOT / "step/components").glob("*.step")}:
        raise ValueError("Missing or unused STEP file in step/components.")
    return models, dnp, lands


def check_components(path, models, dnp):
    """KiCad can export an assembly even when a model cannot be loaded."""
    step = path.read_text(encoding="utf-8")
    refs = Counter(re.findall(r"NEXT_ASSEMBLY_USAGE_OCCURRENCE\(\s*'\d+',\s*'([^']+)'", step))
    products = set(re.findall(r"PRODUCT\(\s*'([^']+)'", step))
    missing = {ref for ref, model in models.items()
               if refs[ref] != 1 or Path(model).stem not in products}
    if missing or refs.keys() & dnp:
        raise ValueError(f"Check assembly references in {path.name} {sorted(missing | (refs.keys() & dnp))}")


def export_compact(work):
    """Use one board solid with all fitted models at the module's actual Z planes."""
    # The raw export omits the physical thickness of coatings. Put their
    # thickness into the dielectric of a temporary copy. KiCad 10 still
    # lifts each model by 0.050 mm. Leave the 0.015 mm legend allowance.
    source = BOARD.read_text(encoding="utf-8")
    for thickness, value, count in (("1.51", "1.6", 1), ("0.035", "0", 2), ("0.01", "0", 2)):
        field = f"(thickness {thickness})"
        if source.count(field) != count:
            raise ValueError("Check the two-layer mechanical stackup.")
        source = source.replace(field, f"(thickness {value})")
    source, changed = re.subn(r"\(offset\s+\(xyz 0 0 0\)", "(offset (xyz 0 0 -0.035)", source)
    if changed != 1234:
        raise ValueError("Recheck model offsets before exporting the compact assembly.")
    board = work / BOARD.name
    board.write_text(source.replace(LOCAL, (ROOT / "step/components").as_posix() + "/"),
                     encoding="utf-8")
    probe = work / COMPACT.name
    probe.touch()
    subprocess.run(["kicad-cli", "pcb", "export", "step", "--grid-origin", "--no-dnp",
                    "--no-extra-pad-thickness", "--force", "-o", probe, board], check=True)
    compact_step(probe)
    return probe


def component_placements(step, root, poses):
    """Follow OCCT placement relationships from each root occurrence to its model and frame."""
    def links(kind, pattern):
        return dict(re.findall(r"(#\d+)\s*=\s*" + kind + pattern, step))

    shapes = links("PRODUCT_DEFINITION_SHAPE", r"\('[^']*','[^']*',\s*(#\d+)\)")
    definitions = links("PRODUCT_DEFINITION", r"\('[^']*','[^']*',\s*(#\d+),")
    versions = links("PRODUCT_DEFINITION_FORMATION", r"\('[^']*','[^']*',\s*(#\d+)\)")
    products = links("PRODUCT", r"\(\s*'([^']*)'")
    usages = {key: (ref, product) for key, ref, product in re.findall(
        r"(#\d+)\s*=\s*NEXT_ASSEMBLY_USAGE_OCCURRENCE\('\d+',\s*'([^']+)',"
        r"\s*'[^']*',\s*#\d+,\s*(#\d+),", step)}
    transforms = {key: (source, target) for key, source, target in re.findall(
        r"(#\d+)\s*=\s*ITEM_DEFINED_TRANSFORMATION\('','',\s*(#\d+),\s*(#\d+)\)", step)}
    relations = links(r"\(\s*REPRESENTATION_RELATIONSHIP",
                      r"\('','',\s*#\d+,\s*" + root + r"\)\s*"
                      r"REPRESENTATION_RELATIONSHIP_WITH_TRANSFORMATION\((#\d+)\)")
    result = {}
    for relation, shape in re.findall(
            r"CONTEXT_DEPENDENT_SHAPE_REPRESENTATION\((#\d+),\s*(#\d+)\)", step):
        if relation not in relations:
            continue
        ref, product = usages[shapes[shape]]
        source, target = transforms[relations[relation]]
        if ref in result:
            raise ValueError(f"Duplicate root reference {ref}.")
        result[ref] = (products[versions[definitions[product]]], poses[source], poses[target])
    if len(result) != len(poses) - 1:
        raise ValueError("Missing or unexpected root component placements.")
    return result


def placements(path):
    """Read each KiCad root placement as an origin, Z axis and X reference direction."""
    step = path.read_text(encoding="utf-8")
    root, axes = re.search(r"(#\d+)\s*=\s*SHAPE_REPRESENTATION\('[^']*',\(([^)]+)\)", step).groups()
    ids = set(re.findall(r"#\d+", axes))
    # Resolve values rather than comparing exporter-specific entity numbers.
    layout = re.findall(
        r"(#\d+)\s*=\s*AXIS2_PLACEMENT_3D\('',\s*(#\d+),\s*(#\d+),\s*(#\d+)\)", step)
    frames = {key: (point, z_axis, x_axis) for key, point, z_axis, x_axis in layout if key in ids}
    if frames.keys() != ids:
        raise ValueError(f"Incomplete root placement in {path.name}.")
    needed = {key for frame in frames.values() for key in frame}
    records = re.findall(
        r"(#\d+)\s*=\s*(CARTESIAN_POINT|DIRECTION)\('',\s*\(([^)]*)\)\)", step)
    values = {(key, kind): tuple(map(float, s.split(",")))
              for key, kind, s in records if key in needed}
    poses = {key: (values[point, "CARTESIAN_POINT"], values[z_axis, "DIRECTION"],
                   values[x_axis, "DIRECTION"]) for key, (point, z_axis, x_axis) in frames.items()}
    if Counter(origin[2] for origin, _, _ in poses.values()) != {0: 2, 1.615: 532, -0.015: 611}:
        raise ValueError(f"Check the component planes in {path.name}.")
    if "OPEN_SHELL(" in step or step.count("ADVANCED_FACE(") != 17170:
        raise ValueError(f"Check the solid geometry in {path.name}.")
    return component_placements(step, root, poses)


def check_board(dxf, rebuild_compact):
    models, dnp, lands = board_models()
    if dxf:
        check_dxf(dxf, lands)
    check_components(ROOT / "step/pcb.step", models, dnp)
    with TemporaryDirectory() as work:
        subprocess.run(["kicad-cli", "pcb", "drc", "--exit-code-violations",
                        "-o", Path(work) / "drc.txt", BOARD], check=True)
        probe = export_compact(Path(work))
        check_components(probe, models, dnp)
        current = placements(probe)
        if rebuild_compact:
            COMPACT.write_bytes(probe.read_bytes())
        check_components(COMPACT, models, dnp)
        if current != placements(COMPACT):
            raise ValueError("Rebuild the compact STEP after moving components.")


def check_snapshot():
    with ZipFile(ROOT / "freecad" / "PCB.FCStd") as archive:
        doc = ElementTree.fromstring(archive.read("Document.xml"))
    stored = doc.find(".//Object[@name='PCB']//Property[@name='SourceSHA256']/String")
    digest = sha256((ROOT / "step/pcb.step").read_bytes()).hexdigest()
    if stored is None or stored.get("value") != digest:
        raise ValueError("Run Rebuild.FCMacro and save the new document as PCB.FCStd.")

    module = (ROOT / "step" / "Radxa_Dragon_Q6A_V1_21.step").read_bytes()
    # A connector can encode a closed internal cavity as a BREP_WITH_VOIDS.
    bodies = module.count(b"MANIFOLD_SOLID_BREP(") + module.count(b"BREP_WITH_VOIDS(")
    if bodies != SOLIDS or b"OPEN_SHELL(" in module or module.count(b"ADVANCED_FACE(") != 86115:
        raise ValueError("Check the exported module solids.")
    colours = {tuple(round(255 * float(v)) for v in group.split(b","))
               for group in re.findall(rb"COLOUR_RGB\('[^']*',([^)]+)\)", module)}
    if not {(36, 95, 57), (14, 14, 14), (235, 186, 74)} <= colours:
        raise ValueError("Check the mask, silkscreen and pad colours.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--dxf", type=Path, help="Original V1.21 2D DXF ZIP from Radxa")
    parser.add_argument("--rebuild-compact", action="store_true",
                        help="Replace the compact STEP with a new KiCad export")
    args = parser.parse_args()
    check_board(args.dxf, args.rebuild_compact)
    check_snapshot()
    print("Radxa Dragon Q6A DRC, both legends, bare J18, CAM1–CAM3, 1016 standard and 127 local placements, "
          f"compact assembly, KiCad STEP digest, colours and {SOLIDS} STEP solids verified.")
