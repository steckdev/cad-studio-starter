include <BOSL2/std.scad>

/* [Dimensions] */
outer_diameter = 96;      // [70:2:120]
total_height = 6.0;       // [4.0:0.5:10.0]
rim_width = 4.0;          // [2.4:0.4:8.0]
recess_depth = 1.6;       // [0.8:0.2:3.0]
sides = 6;                // [6:1:12]

/* [Details] */
bottom_chamfer = 0.5;     // [0.0:0.1:1.0]
corner_rounding = 6.0;    // [2.0:0.5:12.0]
ring_count = 3;           // [1:1:5]
ring_groove_width = 1.6;  // [1.2:0.2:2.4]
ring_groove_depth = 0.6;  // [0.4:0.2:1.0]

/* [Hidden] */
$fn = 64;
inner_d = outer_diameter - 2 * rim_width;
inner_r = inner_d / 2;

module coaster_body() {
    outer_2d = round_corners(regular_ngon(n = sides, d = outer_diameter), radius = corner_rounding);
    inner_2d = round_corners(regular_ngon(n = sides, d = inner_d), radius = max(1.0, corner_rounding - rim_width * 0.6));

    difference() {
        // Outer rounded polygon body with 0.5 mm elephant's foot chamfer grounded at Z = 0
        offset_sweep(
            outer_2d,
            height = total_height,
            bottom = os_chamfer(width = bottom_chamfer),
            top = os_chamfer(width = 0.6)
        );

        // Recessed cup well
        up(total_height - recess_depth)
            linear_extrude(height = recess_depth + 0.4)
                polygon(inner_2d);

        // Concentric decorative drainage grooves
        for (i = [1 : ring_count]) {
            r_mid = (inner_r * 0.78) * (i / ring_count);
            if (r_mid > ring_groove_width + 2) {
                up(total_height - recess_depth - ring_groove_depth)
                    tube(
                        h = ring_groove_depth + 0.2,
                        or = r_mid + ring_groove_width / 2,
                        ir = r_mid - ring_groove_width / 2,
                        anchor = BOTTOM
                    );
            }
        }
    }
}

coaster_body();
