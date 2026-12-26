# Run on an imported rigid asset after check_glb.py. The second path points to its passing JSON report.
extends SceneTree

const TOLERANCE_M := 0.0001
var failed := false
var nodes := {}
var players: Array[AnimationPlayer] = []


func _initialize() -> void:
    verify.call_deferred()


func problem(message: String) -> void:
    failed = true
    printerr("FAIL  ", message)


func collect(node: Node) -> void:
    if node is Node3D:
        var key := String(node.name)
        if nodes.has(key):
            problem("Duplicate imported node " + key)
        nodes[key] = node
    if node is AnimationPlayer:
        players.append(node)
    for child in node.get_children():
        collect(child)


func motion(clip: String, part: String) -> void:
    var matches := players.filter(func(p): return p.has_animation(clip))
    if matches.size() != 1 or not nodes.has(part):
        problem("Expected one animation player with %s and named part %s" % [clip, part])
        return
    var player: AnimationPlayer = matches.front()
    var target: Node3D = nodes[part]
    player.play(clip)
    player.advance(0)
    var initial := target.global_transform
    var moved := false
    for sample in range(1, 25):
        player.seek(player.current_animation_length * sample / 24.0, true)
        if not initial.is_equal_approx(target.global_transform):
            moved = true
    if not moved:
        problem("No sampled movement of %s during %s" % [part, clip])


func check_bounds(bounds: Array) -> void:
    var low := Vector3.INF
    var high := -Vector3.INF
    for node in nodes.values():
        if node is MeshInstance3D and node.mesh:
            for index in node.mesh.get_surface_count():
                var vertices: PackedVector3Array = node.mesh.surface_get_arrays(index)[Mesh.ARRAY_VERTEX]
                for v in node.global_transform * vertices:
                    low = low.min(v)
                    high = high.max(v)
    var expected_low := Vector3(bounds[0][0], bounds[0][2], -bounds[1][1])
    var expected_high := Vector3(bounds[1][0], bounds[1][2], -bounds[0][1])
    var drift := maxf(low.distance_to(expected_low), high.distance_to(expected_high))
    if drift > TOLERANCE_M:
        problem("Rest bounds drift %.6f m" % drift)


func verify() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size() not in [2, 4]:
        printerr("Expected -- res://asset.glb report.json [clip_name moving_node]")
        quit(2)
        return
    var report = JSON.parse_string(FileAccess.get_file_as_string(args[1]))
    if not report is Dictionary or not report.get("nodes") or not report.get("checks") or not report.get("bounds_m"):
        printerr("Expected a check_glb.py report")
        quit(2)
        return
    for check in report.checks:
        if not check.ok:
            printerr("Source check failed: ", check.name)
            quit(1)
            return
    var packed := load(args[0]) as PackedScene
    if not packed:
        printerr("Import the model first")
        quit(2)
        return
    var scene := packed.instantiate()
    root.add_child(scene)
    # Godot normally wraps the GLB in a file-named root. The same name may occur inside.
    for child in scene.get_children():
        collect(child)
    if not nodes.has(String(scene.name)) and scene is Node3D:
        nodes[String(scene.name)] = scene
    for key in report.nodes:
        var entry = report.nodes[key]
        var part := nodes.get(key) as Node3D
        if not part:
            problem("Missing node " + key)
            continue
        if entry.mesh != (part is MeshInstance3D and part.mesh != null and part.mesh.get_surface_count() > 0):
            problem("Mesh type or surface mismatch on " + key)
        if entry.parent != null and String(part.get_parent().name) != entry.parent:
            problem("Wrong parent for " + key)
        var expected := Vector3(entry.at[0], entry.at[2], -entry.at[1])
        var drift := expected.distance_to(part.global_position)
        if drift > TOLERANCE_M:
            problem("%s origin drift %.6f m" % [key, drift])
    check_bounds(report.bounds_m)
    if args.size() == 4:
        motion(args[2], args[3])
    print("FAIL" if failed else "PASS", "  Godot import ", args[0], "  checked nodes ", report.nodes.size())
    scene.free()
    quit(1 if failed else 0)
