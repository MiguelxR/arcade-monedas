extends GutTest
## Carga todo el código y las escenas, para que un archivo roto falle aunque nadie lo use aún.


func test_all_scripts_and_scenes_load() -> void:
	for folder: String in ["res://logic", "res://scenes"]:
		for path: String in _files_in(folder):
			var resource: Resource = load(path)
			assert_not_null(resource, path)
			if resource is GDScript:
				var script: GDScript = resource
				assert_true(script.can_instantiate(), path)


func _files_in(folder: String) -> Array[String]:
	var found: Array[String] = []
	for file: String in DirAccess.get_files_at(folder):
		if file.get_extension() in ["gd", "tscn"]:
			found.append(folder.path_join(file))
	for child: String in DirAccess.get_directories_at(folder):
		found.append_array(_files_in(folder.path_join(child)))
	return found
