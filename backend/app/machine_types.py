"""The official machine types: what a machine is, whatever its owner calls it.

General types, not brands or models. The key is stored and sent to the scanner,
so never rename one; the label is only for people and for the model to read.
"""

MACHINE_TYPES: dict[str, str] = {
    # Chest
    "chest_press": "Seated chest press machine",
    "incline_chest_press": "Incline chest press machine",
    "decline_chest_press": "Decline chest press machine",
    "pec_deck": "Pec deck / rear delt fly machine",
    # Shoulders
    "shoulder_press": "Shoulder press machine",
    "lateral_raise": "Lateral raise machine",
    # Back
    "lat_pulldown": "Lat pulldown, one cable and a long bar",
    "dual_lat_pulldown": "Lat pulldown, two independent pulleys or arms",
    "seated_cable_row": "Seated cable row",
    "row_machine": "Seated row machine, chest supported",
    "t_bar_row": "T-bar row",
    "pullover": "Pullover machine",
    "back_extension": "Seated back extension machine",
    "back_extension_bench": "Back extension bench / Roman chair",
    "assisted_pull_up": "Assisted pull-up and dip machine",
    # Arms
    "biceps_curl": "Biceps curl machine",
    "triceps_extension": "Triceps extension machine",
    "dip_machine": "Seated dip machine",
    # Cables
    "single_cable": "Single adjustable cable column",
    "dual_cable": "Dual adjustable cable machine / functional trainer / cable crossover",
    "multi_station": "Jungle gym: cable multi-station, several cable exercises on one frame",
    # Core
    "ab_crunch": "Abdominal crunch machine",
    "torso_rotation": "Torso rotation machine",
    "captains_chair": "Captain's chair / pull-up and dip tower",
    # Quads and full leg
    "leg_extension": "Leg extension machine",
    "leg_extension_curl": "Combined leg extension and leg curl machine",
    "seated_leg_press": "Seated or horizontal leg press, weight stack",
    "plate_loaded_leg_press": "Leg press, plate loaded, usually angled",
    "hack_squat": "Hack squat machine",
    "pendulum_squat": "Pendulum squat machine",
    "belt_squat": "Belt squat machine",
    "smith_machine": "Smith machine",
    # Hamstrings, glutes and hips
    "lying_leg_curl": "Lying leg curl machine",
    "seated_leg_curl": "Seated leg curl machine",
    "standing_leg_curl": "Standing leg curl machine",
    "hip_thrust": "Hip thrust / glute bridge machine",
    "glute_kickback": "Glute kickback machine",
    "multi_hip": "Multi-hip (total hip) machine",
    "hip_abduction": "Hip abduction machine, legs push out",
    "hip_adduction": "Hip adduction machine, legs squeeze in",
    "hip_abduction_adduction": "Combined hip abduction and adduction machine",
    # Calves
    "standing_calf": "Standing calf raise machine",
    "seated_calf": "Seated calf raise machine",
    # Free weights and benches
    "barbell": "Barbell",
    "ez_bar": "EZ curl bar, bent",
    "straight_bar": "Short straight curl bar",
    "trap_bar": "Trap bar",
    "dumbbell": "Dumbbells",
    "kettlebell": "Kettlebells",
    "squat_rack": "Squat rack / power rack",
    "bench_press": "Flat bench press station",
    "incline_bench_press": "Incline bench press station",
    "decline_bench": "Decline bench",
    "adjustable_bench": "Adjustable or incline bench",
    "preacher_bench": "Preacher curl bench",
    "stability_ball": "Stability ball",
    "other": "Something else",
}
