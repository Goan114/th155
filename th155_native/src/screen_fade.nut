// graphics.nut FadeTask/FadeOut/FadeIn semantics. The offline battle starts
// after the title's fade-in; this front-slot rectangle therefore starts clear.
return function() {
    local g=::graphics,active=false;
    local retained="NativeFadeRectHost"in getroottable() && "NativeReplayHost"in getroottable() &&
                   NativeReplayHost.Readable("ui-fade-Update.bin");
    dofile("/graphics_visibility.nut");
    g.backgroundVisible <- true;
    g.ShowBackground <- function(visible){backgroundVisible=visible;};
    if(retained) {
        // Original native Rectangle properties retain float storage even
        // when the retained Update clamps with integer0/1. No render-slot
        // registration: the existing native fade packet owns this rectangle.
        g.fade_rect <- ::NativeFadeRectHost.Rectangle();
        g.fade_rect.SetPosition(-1,-1,1281,721);
        g.fade_rect.SetColor(0,0,0,0);g.fade_rect.visible=false;
        local FadeTask=class {
            count=0;alpha_delta=0;callback_function=null;
            Update=loadfile("/ui-fade-Update.bin");
        };
        g.fade_task <- FadeTask();
        local fadeOut=loadfile("/ui-fade-FadeOut.bin"),fadeIn=loadfile("/ui-fade-FadeIn.bin");
        // Loaded inner closures have no parent-captured default parameters.
        // Supply every argument; preserve the original function bytes.
        g.FadeOut <- function(count,callback=null,red=0,green=0,blue=0) {
            return fadeOut.call(this,count,callback,red,green,blue);
        };
        g.FadeIn <- function(count,callback=null){return fadeIn.call(this,count,callback);};
        g.IsFading <- loadfile("/ui-fade-IsFading.bin");
    } else {
      // Calibrated packages without the retained fade resources preserve the
      // older standalone path. Native UI packages explicitly install them.
      g.fade_rect <- {alpha=0.0,red=0.0,green=0.0,blue=0.0,visible=false};
      g.fade_task <- {count=0,alpha_delta=0.0,callback_function=null};
      g.FadeOut <- function(count,callback=null,red=0,green=0,blue=0) {
        fade_rect.red=red.tofloat();fade_rect.green=green.tofloat();fade_rect.blue=blue.tofloat();
        fade_rect.visible=true;
        fade_task.count=count;fade_task.callback_function=callback;
        fade_task.alpha_delta=(1.0-fade_rect.alpha)/count.tofloat();
        active=true;
    };
    g.FadeIn <- function(count,callback=null) {
        fade_rect.visible=true;
        fade_task.count=count;fade_task.callback_function=callback;
        fade_task.alpha_delta=-fade_rect.alpha/count.tofloat();
        active=true;
    };
      g.IsFading <- function(){return fade_rect.visible;};
    }
    return {
        uses_loop_tasks=retained,
        update=function() {
            if(retained)throw "retained fade is advanced by its original loop task";
            if(!active)return;
            local r=g.fade_rect,t=g.fade_task;
            r.alpha+=t.alpha_delta;
            if(r.alpha<0)r.alpha=0.0;
            else if(r.alpha>1)r.alpha=1.0;
            // The retail PINC compares the old count, then stores count-1.
            if(t.count--==0) {
                active=false;
                if(t.alpha_delta<0)r.visible=false;
                if(t.callback_function)t.callback_function();
            }
        },
        packet=function() {
            local r=g.fade_rect;
            local simple="simpleBackground"in g && g.simpleBackground;
            local text=format("%d,%.9g,%.9g,%.9g,%.9g,%d,%.9g,%d",r.visible?1:0,r.alpha,r.red,r.green,r.blue,
                          g.fade_task.count,g.fade_task.alpha_delta,g.backgroundVisible?1:0);
            local stage="NativeStage3D"in getroottable()?NativeStage3D.Packet():",0,0";
            local effect="NativeEffectCamera"in getroottable()?NativeEffectCamera.Packet():"";
            return text+(simple?",1":",0")+stage+format(",%d,%d,%d,%d",effect.len()?3:2,
                g.slot.actor.visible?1:0,g.slot.info.visible?1:0,g.slot.info_back.visible?1:0)+effect;
        }
    };
};
