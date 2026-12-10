// Original actor class construction. Instances and simulation remain owned by
// the battle runtime; this installer defines reusable prototypes and PAT banks.
return function() {
    local data=dofile("/actor-definitions.nut"),compile=::manbow.CompileFile;
    local extra=dofile("/native-extra-actor-scripts.nut");
    local absentPalette=("optional_palette_absences"in extra)?extra.optional_palette_absences:[];
    foreach(path,file in extra.scripts)data.scripts[path] <- file;
    foreach(path,file in extra.pattern_files)data.pattern_files[path] <- file;
    foreach(path,file in extra.palette_files)data.palette_files[path] <- file;
    data.scripts["data/actor/initialize.nut"] <- "/actor-initialize.bin";
    foreach(path,file in dofile("/native-stage-scripts.nut"))data.scripts[path] <- file;
    local storyFiles=dofile("/native-story-effects.nut");
    local absentPAT=("absent_patterns"in storyFiles)?storyFiles.absent_patterns:[];
    foreach(path,file in storyFiles.patterns)data.pattern_files[path] <- file;
    foreach(name,file in storyFiles.methods)data.methods[name] <- file;
    dofile("/player_input_host.nut")(data.input_methods);
    ::NativeSelect.registerPatterns(data.hud_patterns);
    ::NativeSelect.registerCSV(data.csv);
    foreach(path,texture in data.textures)::NativeUI.addTexture(path,texture);
    ::manbow.CompileFile=function(path,env) {
        if(path in data.scripts){loadfile(data.scripts[path]).call(env);return true;}
        //424edc..4251c0 returns false when the original resource is absent.
        //This list is derived from the effective PAK index,not a catch-all.
        if(data.missing_script_literals.find(path)!=null)return false;
        return compile(path,env);
    };
    class ActorDefinition extends ::NativeActorHost.Actor2D {
        anime=null;spellcard=null;lastword=null;
        function _typeof(){return ".?AV?$Class@VActor2D@Manbow@@V?$SharedPoolAllocator@VActor2D@Manbow@@@Sqrat@@@Sqrat@@";}
        static takeBindings={};static frameBindings={};static flagBindings={};static staticBindings={};
        static function DerivedClass(){return class extends ActorDefinition {};}
        static function BindTakeVariable(name,index){takeBindings[name] <- index;::NativeActorHost.Bind(name,0,index);}
        static function BindFrameVariable(name,index){frameBindings[name] <- index;::NativeActorHost.Bind(name,1,index);}
        static function BindFrameFlag(name,index){flagBindings[name] <- index;::NativeActorHost.Bind(name,2,index);}
        static function DefineStaticVariable(name,value){staticBindings[name] <- value;::NativeActorHost.DefineStatic(name,value);}
    }
    class DefinitionManager {
        native=null;
        constructor(){native=::NativeActorManagerHost.Actor2DManager();}
        function SetGroup(group){native.SetGroup(group);}
        function GetAnimationSet2D(){return native.GetAnimationSet2D();}
        function GetGlobalAnimation(index){return native.GetGlobalAnimation(index);}
        function Update(){native.Update();}
        function CreateActor2D(cls,x,y,direction,initialize,param){return native.CreateActor2D(cls,x,y,direction,initialize,param);}
        function CreateActor2DDynamic(cls,x,y,direction,initialize,param){return native.CreateActor2DDynamic(cls,x,y,direction,initialize,param);}
        function CreateActor2DStencil(cls,x,y,direction,initialize,param){return native.CreateActor2DStencil(cls,x,y,direction,initialize,param);}
        function LoadAnimationData(path,palettePath=null) {
            //47a890 returnsfalse beforechanging thepersistent bank when the
            //original package hasnoentry. Unprepared existing PATs stillfail.
            if(absentPAT.find(path)!=null)return false;
            local palette=palettePath!=null && absentPalette.find(palettePath)==null?data.palette_files[palettePath]:null;
            return native.LoadAnimationData(data.pattern_files[path],palette);
        }
    }
    ::manbow.Actor2D <- ActorDefinition;
    ::manbow.Actor2DManager <- DefinitionManager;
    ::manbow.Actor2DProcGroup <- ::NativeActorProcGroupHost.Actor2DProcGroup;
    ::manbow.InputCommand <- ::NativeInputCommandHost.InputCommand;
    ::manbow.Sensor <- ::NativeSensorHost.Sensor;
    ::manbow.actor2d_static_variable <- ActorDefinition.staticBindings;
    ::manbow.effect.LoadEffect <- ::EffectHit.Load;
    ::effect.Load <- ::manbow.effect.LoadEffect;
    // Preserve the original module's fields and complete API,including the
    // teardown state used after replay/VS termination.
    loadfile("/actor-module.bin").call(::actor);
    loadfile(data.scripts["data/actor/class.nut"]).call(getroottable());
    // actor-module.bin already executes initialize.nut, which registers the
    // seven input commands. Keep those IDs: registering again appends seven
    // redundant patterns and replaces the actor's original 0..6 handles.
    foreach(path in data.common_scripts)
        if(path!="data/actor/script/input_command.nut")loadfile(data.scripts[path]).call(ActorDefinition);
    foreach(path in ["data/actor/effect.nut","data/actor/object_common.nut"])
        loadfile(data.scripts[path]).call(ActorDefinition);
    ::actor.effect_class=ActorDefinition.DerivedClass();
    foreach(name in ["effect_member","effect_update","effect_function"])
        loadfile(data.scripts["data/actor/script/"+name+".nut"]).call(::actor.effect_class);
    ::actor.effect_class.effect_class <- ::actor.effect_class.weakref();
    ::actor.actor_list <- {};
    ::actor.story_effect_mgr <- null;
    foreach(name,path in data.methods)::actor[name] <- loadfile(path);
    local setStory=::actor.SetStoryEffect;
    ::actor.SetStoryEffect=function(x,y,direction,initialize,param,parent=null) {
        return setStory.call(this,x,y,direction,initialize,param,parent);
    };
    local setLight=::actor.SetEffectLight;
    ::actor.SetEffectLight=function(x,y,motion,take=0) {
        return setLight.call(this,x,y,motion,take);
    };
    local setEffect=::actor.SetEffect;
    ::actor.SetEffect=function(x,y,direction,initialize,param,parent=null) {
        return setEffect.call(this,x,y,direction,initialize,param,parent);
    };
    ::actor.Initialize();
};
