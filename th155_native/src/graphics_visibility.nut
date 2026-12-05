// Keep graphics slot identities across worlds. The original ShowActor closure
// owns which slots change;renderers consume these same slot visibility values.
foreach(name in ["actor","info","info_back","status"]) {
    if(!(name in ::graphics.slot))::graphics.slot[name] <- {};
    local slot=::graphics.slot[name];
    slot.visible <- true;
    slot.Show <- function(value){visible=value;};
}
::graphics.ShowActor <- loadfile("/graphics-ShowActor.bin");
