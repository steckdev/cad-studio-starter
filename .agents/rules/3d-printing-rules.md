---
trigger: always_on
---

# 3D Printing Design Guidelines

All designs must be generated following these 3D printing guidelines to ensure they slice and print correctly.

## 20 Best 3D Printing Guidelines

1. **Manifold Geometry (Watertightness):** All 3D models must be closed, manifold shapes. Avoid zero-thickness walls, self-intersecting faces, or open boundaries.
2. **Multi-Color Watertight Boundaries:** When designing for multi-material/color printing, avoid overlapping solid volumes that cause CGAL to discard internal boundaries. Instead, use non-overlapping touching solids (using `difference` or `intersection` to subtract mating surfaces) so each color mesh is a closed, watertight manifold.
3. **Overhang Angles:** Design parts to avoid overhangs greater than 45-50 degrees from the vertical to print without supports.
4. **Bridging:** Limit horizontal bridges to reasonable spans (less than 10-15mm) and ensure they have flat, secure anchor points on both ends.
5. **No Floating Parts:** Ensure all features of a model are structurally connected. Avoid disconnected shells or parts that float in mid-air.
6. **Print-in-Place Clearance:** For moving or interlocking print-in-place parts (hinges, joints), maintain a clearance gap of at least 0.3mm to 0.4mm depending on the printer's resolution.
7. **Base / Bed Contact:** Provide a flat, stable base area for the print to adhere to the bed. Use chamfers or fillets on the bottom edge to prevent warping.
8. **First-Layer Elephant's Foot Compensation:** Add a small bottom chamfer (e.g., 0.5mm at 45 degrees) to counteract the widening of the first layer (elephant's foot).
9. **Wall Thickness:** Ensure wall thicknesses are multiples of the default nozzle line width (typically 0.4mm nozzle = 0.8mm, 1.2mm, or 1.6mm walls).
10. **Avoid Sharp Internal Corners:** Use fillets or chamfers on internal vertical joints to reduce stress concentration and prevent mechanical failure.
11. **Vertical Hole Sizing:** Vertical holes printed in FDM tend to shrink. Compensate by oversizing vertical holes by 0.1mm - 0.2mm in the SCAD model.
12. **Horizontal Hole Design (Teardrops):** Avoid large horizontal circular holes. Use a teardrop profile (rotated square at 45 degrees) for the upper half to print without supports.
13. **Thread Design:** When modeling screw threads, use trapezoidal or triangular profiles with angles of 45-60 degrees. Avoid fine threads; pitch should be at least 1.0mm-1.5mm.
14. **Avoid Thin Horizontal Features:** Thin horizontal flaps or plates below 0.8mm height may warp or fail to slice. Ensure thin horizontal features have a minimum thickness of 3 layers (e.g., 0.6mm).
15. **Flat Horizontal Ceiling Supports:** When a ceiling has a hollow cavity beneath, make sure the ceiling is flat or sloped rather than dome-shaped, or use a step-down bridge strategy to print cleanly.
16. **Embossed and Engraved Details:** For text or logos, emboss (raise) them by at least 0.5mm to 1.0mm, or engrave (recess) them by at least 0.4mm to 0.8mm.
17. **Model Orientation:** Design parts to print in their default orientation without requiring rotation in the slicer.
18. **Avoid Thin Vertical Needles:** Tall, thin columns or pins (under 2mm diameter) will wobble during printing and fail. Taper them or add ribs/support fins.
19. **Chamfers vs Fillets on Vertical Axes:** Use chamfers instead of fillets for horizontal overhangs to ensure the slope is constant and doesn't exceed the printable overhang threshold.
20. **Chamfer/Fillet on Bottom Edges:** Ensure that any base chamfer or round-over doesn't create an overhang that is too shallow near the build plate, which can cause peeling.
