"""Unreal Editor Python. Use a fresh /Game folder in a disposable authoring project."""
import sys, json, re
from pathlib import Path
sys.dont_write_bytecode=True
import unreal
import unreal as ue
import unreal as u
import shaders

AT=u.AssetToolsHelpers.get_asset_tools()
LIB=u.EditorAssetLibrary
L=u.MaterialEditingLibrary
DEST=None

FX = unreal.FXConverterUtilitiesLibrary


def _args(path, version=None):
    data = FX.create_asset_data("/Niagara/" + path + "." + path.rsplit("/", 1)[1])
    return unreal.CreateScriptContextArgs(data, version) if version else unreal.CreateScriptContextArgs(data)


def _set(script, key, value, enabled=False):
    if not script.set_parameter(key, value, enabled, enabled):
        raise RuntimeError("Niagara input unavailable: " + key)


def _input_enum(name, value):
    return FX.create_script_input_enum("/Niagara/Enums/" + name + "." + name.rsplit("/", 1)[-1], value)


def _emitter(ctx, name, count, order, mesh, start, life):
    emitter = ctx.add_empty_emitter(name)
    emitter.set_local_space(True)
    cat = unreal.ScriptExecutionCategory
    number = FX.create_script_input_float

    def add(stage, path, version=None):
        return emitter.find_or_add_module_script(
            path.rsplit("/", 1)[1], _args("Modules/" + path, version), stage)

    state = add(cat.EMITTER_UPDATE, "Emitter/EmitterState", [1, 0])
    _set(state, "Life Cycle Mode", _input_enum("ENiagaraEmitterLifeCycleMode", "Self"))
    _set(state, "Loop Behavior", _input_enum("ENiagara_EmitterStateOptions", "Once"))
    _set(state, "Loop Duration", number(max(2.,life+1.)))
    _set(state, "Inactive Response", _input_enum("ENiagaraInactiveMode", "Complete (Let Particles Finish then Kill Emitter)"))
    burst = add(cat.EMITTER_UPDATE, "Emitter/SpawnBurst_Instantaneous", [1, 1])
    _set(burst, "Spawn Count", FX.create_script_input_int(count))
    _set(burst, "Spawn Time", number(.5+start))
    init = add(cat.PARTICLE_SPAWN, "Spawn/Initialization/V2/InitializeParticle", [1, 0])
    _set(init, "Lifetime", number(life))
    _set(init, "Mesh Scale Mode", _input_enum("ENiagara_SizeScaleMode", "Uniform"))
    _set(init, "Mesh Uniform Scale", number(1.), True)
    shape = add(cat.PARTICLE_SPAWN, "Spawn/Location/V2/ShapeLocation")
    _set(shape, "Shape Primitive", _input_enum("Location/ENiagara_LocationShapes", "Sphere"))
    _set(shape, "Sphere Radius", number(500.))
    add(cat.PARTICLE_UPDATE, "Update/Lifetime/ParticleState", [1, 1])

    _render(emitter, mesh, order, "MeshRenderer")



def _render(emitter,mesh,order,tag):
    entry = unreal.NiagaraMeshRendererMeshProperties()
    entry.set_editor_property("mesh", mesh)
    renderer = unreal.NiagaraMeshRendererProperties()
    renderer.set_editor_property("meshes", [entry])
    renderer.set_editor_property("sort_order_hint", order)
    renderer.set_editor_property("sort_mode", unreal.NiagaraSortMode.VIEW_DEPTH)
    renderer.set_editor_property("enable_frustum_culling", False)
    renderer.set_editor_property("enable_camera_distance_culling", False)
    # GPUScene can cull mesh instances separately. Bounds must include WPO.
    renderer.set_editor_property("mesh_bounds_scale", unreal.Vector(560., 390., 345.))
    emitter.add_renderer(tag, renderer)


def _enum(kind, value):
    # Some engine revisions split embedded capitals differently in Python.
    canonical = value.upper().replace("_", "")
    return getattr(kind, next(k for k in dir(kind) if k.upper().replace("_", "") == canonical))


def _props(obj, **kwargs):
    for k, value in kwargs.items():
        obj.set_editor_property(k, value)
    return obj


def _save(obj):
    if not LIB.save_loaded_asset(obj, only_if_is_dirty=False):
        raise RuntimeError("Cannot save " + obj.get_path_name())
    return obj


def _fbx_settings(task):
    # Interchange may otherwise build material assets from the blank slot names.
    # This CVar applies only to the importing editor process.
    try:
        world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
        if world:
            ue.SystemLibrary.execute_console_command(world, "Interchange.FeatureFlags.Import.FBX 0")
    except Exception as exc:
        ue.log_warning("FBX feature flag unchanged: " + str(exc))
    options = _props(ue.FbxImportUI(), automated_import_should_detect_type=False,
                   import_as_skeletal=False, import_mesh=True,
                   original_import_type=ue.FBXImportType.FBXIT_STATIC_MESH,
                   import_materials=False, import_textures=False, import_animations=False,
                   mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH)
    data = options.get_editor_property("static_mesh_import_data")
    _props(data, combine_meshes=True, auto_generate_collision=False,
         generate_lightmap_u_vs=False, convert_scene=True, convert_scene_unit=True,
         force_front_x_axis=False, import_uniform_scale=1.0, import_rotation=ue.Rotator(),
         import_translation=ue.Vector(),
         normal_import_method=_enum(ue.FBXNormalImportMethod, "FBXNIM_ImportNormals"))
    for key in ("build_nanite", "remove_degenerates"):
        try:
            data.set_editor_property(key, False)
        except Exception as exc:
            ue.log_warning("optional import setting " + key + ": " + str(exc))
    task.options = options
    task.factory = ue.FbxFactory()


def _import(path, label, kind):
    task = _props(ue.AssetImportTask(), filename=path.as_posix(), destination_path=DEST,
                destination_name=label, automated=True, save=False, replace_existing=False)
    if kind is ue.StaticMesh:
        _fbx_settings(task)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    for obj in task.get_objects():
        if isinstance(obj, kind):
            return obj
    for path_name in task.imported_object_paths:
        obj = LIB.load_asset(path_name)
        if isinstance(obj, kind):
            return obj
    raise RuntimeError("No " + kind.__name__ + " from " + str(path))



def make(name,role,data,textures):
    mat=AT.create_asset('M_'+name,DEST,u.Material,u.MaterialFactoryNew())
    if not mat:raise RuntimeError('Cannot create '+name)
    additive=role in (1,2,4,5,9)
    _props(mat,shading_model=u.MaterialShadingModel.MSM_UNLIT,
        blend_mode=u.BlendMode.BLEND_ADDITIVE if additive else u.BlendMode.BLEND_TRANSLUCENT,
        used_with_niagara_mesh_particles=True,two_sided=True)
    def node(cls,x,y):
        return L.create_material_expression(mat,getattr(u,'MaterialExpression'+cls),x,y)
    cache={}
    def expr(key):
        if key in cache:return cache[key]
        classes={'UV':'TextureCoordinate','T':'ParticleRelativeTime','Rnd':'ParticleRandom',
                 'Cam':'CameraPositionWS','Pos':'ParticlePositionWS','Rel':'Subtract'}
        cls=classes.get(key,'TextureObjectParameter' if key in textures else 'ScalarParameter')
        obj=node(cls,-1090,len(cache)*185-455)
        if cls=='ScalarParameter':_props(obj,parameter_name=key,default_value=1.)
        if cls=='TextureObjectParameter':
            sampler='SamplerType_Color' if textures[key].get_editor_property('srgb') else 'SamplerType_LinearColor'
            _props(obj,parameter_name=key,texture=textures[key],
                   sampler_type=_enum(u.MaterialSamplerType,sampler))
        if key=='Rel':
            wp=node('WorldPosition',-1480,840)
            wp.set_editor_property('world_position_shader_offset',u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
            if not L.connect_material_expressions(wp,'',obj,'A'):raise RuntimeError('Failed to wire a material input for '+str(name))
            if not L.connect_material_expressions(expr('Pos'),'',obj,'B'):raise RuntimeError('Failed to wire a material input for '+str(name))
        cache[key]=obj
        return obj
    def shader(body,keys,vertex):
        custom=node('Custom',-590,890 if vertex else -170)
        custom.set_editor_property('code',body)
        custom.set_editor_property('description',name+(' motion' if vertex else ' color'))
        custom.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3 if vertex else u.CustomMaterialOutputType.CMOT_FLOAT4)
        pins=[]
        for key in keys:
            pin=u.CustomInput()
            pin.set_editor_property('input_name',key)
            pins.append(pin)
        custom.set_editor_property('inputs',pins)
        for key in keys:
            if not L.connect_material_expressions(expr(key),'',custom,key):raise RuntimeError('pin '+key)
        return custom
    inputs=[k for k,roles in shaders.DETAILS.items() if k in textures and role in roles]
    px=shader(shaders.pixel(data,role,inputs),['T','UV','Rnd','Ink','EmissionGain','LayerOpacity']+inputs,False)
    for i,prop in enumerate([u.MaterialProperty.MP_EMISSIVE_COLOR,u.MaterialProperty.MP_OPACITY]):
        mask=node('ComponentMask',-220,i*145)
        for channel in 'rgba':mask.set_editor_property(channel,(channel=='a')==bool(i))
        if not L.connect_material_expressions(px,'',mask,''):raise RuntimeError('Failed to wire a material input for '+str(name))
        if not L.connect_material_property(mask,'',prop):raise RuntimeError('Failed to wire a material input for '+str(name))
    vx=shader(shaders.vertex(data,role),['T','UV','Rnd','Rel','Pos','Cam','Path','LayerDepth'],True)
    if not L.connect_material_property(vx,'',u.MaterialProperty.MP_WORLD_POSITION_OFFSET):raise RuntimeError('Failed to wire a material input for '+str(name))
    L.recompile_material(mat)
    return _save(mat)

# Name, burst size, translucency order. The front joint uses a rolled grid.
PARTS=[('Body',1,1),('Lip',1,3),('Forks',1,4),('Islands',1,5),('Contact',1,11),
       ('Sparks',109,7),('Chips',96,6),('Mist',41,-2),('Dust',37,-4),('Flicker',47,10)]

def create(source,destination,maps=None):
    global DEST
    folder=Path(source).resolve()
    if not re.fullmatch(r'/Game/(?:[a-zA-Z0-9_]+/)*[a-zA-Z0-9_]+',destination):
        raise ValueError('Choose a new /Game/Authoring/Take01 style package path')
    if LIB.does_directory_exist(destination):
        raise FileExistsError('Choose an unused package directory')
    for filename in ['T_Ink.png','T_Path.png','Ribbon.fbx','Quad.fbx','manifest.json']:
        if not (folder/filename).is_file():raise FileNotFoundError(filename)
    data=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    if data['hz']!=480 or data['stations']!=25 or not data['strikes']:raise ValueError('Invalid manifest')
    DEST=destination
    textures={}
    for key,path in (maps or {}).items():
        if key not in shaders.DETAILS:raise ValueError('Unknown map '+str(key))
        tex=LIB.load_asset(path)
        if not isinstance(tex,u.Texture2D):raise ValueError('Expected a local Texture2D for '+key)
        textures[key]=tex
    for name in ('Ink','Path'):
        tex=_import(folder/('T_'+name+'.png'),'T_'+name,u.Texture2D)
        _props(tex,srgb=False,never_stream=True,compression_no_alpha=False,
               compression_settings=_enum(u.TextureCompressionSettings,'TC_VectorDisplacementmap'),
               mip_gen_settings=_enum(u.TextureMipGenSettings,'TMGS_NoMipmaps'))
        textures[name]=_save(tex)
    meshes=[_save(_import(folder/(k+'.fbx'),k,u.StaticMesh)) for k in ('Ribbon','Quad')]
    mats=[make(name,i,data,textures) for i,(name,count,order) in enumerate(PARTS)]
    ns=AT.create_asset('NS_Slash',DEST,u.NiagaraSystem,u.NiagaraSystemFactoryNew())
    if not ns:raise RuntimeError('Cannot create system')
    ctx=FX.create_system_conversion_context(ns)
    try:
        for role,(name,count,order) in enumerate(PARTS):
            model=meshes[int(role>=5)].get_path_name().split('.')[0]
            mesh=LIB.duplicate_asset(model,DEST+'/SM_'+name)
            if not mesh:raise RuntimeError('Mesh '+name)
            mesh.set_material(0,mats[role])
            _save(mesh)
            _emitter(ctx,name,count,order,mesh,0.,float(data['life']))
        ctx.finalize()
        _save(ns)
    finally:
        ctx.cleanup()
    u.log('Saved '+ns.get_path_name()+' using '+str(len(PARTS))+' mesh emitters')
    return ns
