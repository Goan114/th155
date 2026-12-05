// Original command reserve methods; the adapter supplies the native button
// pulse and the already calibrated direction/BBB matcher histories.
local update=loadfile("/input-command-update.bin");
local reset=loadfile("/input-command-reset.bin");
local resetAll=loadfile("/input-command-reset-all.bin");
return function(player) {
    local command={reserve_count=0,rsv_x=0,rsv_y=0,
        rsv_k0=0,rsv_k1=0,rsv_k2=0,rsv_k3=0,rsv_k3_r=0,rsv_k4=0,rsv_k5=0,
        rsv_k01=0,rsv_k12=0,rsv_k23=0,ban_slide=0,ban_b=0,
        device=player.input,Update=update,ResetReserve=reset,ResetAllReserve=resetAll,
        bbbHistory=array(20,0),bbbCursor=0,bbbCount=0,edges=0,
        directionHistory=array(15,0),directionCursor=0,dashFront=false,dashBack=false};
    local buttons=["b0","b1","b2","b3","b4","b5"];
    local device=player.input;
    command.com <- {b0=0,b1=0,b2=0,b3=0,b4=0,b5=0,
        Update=function(direction) {
            // Retail4743e1..47445e: a rising device button sets3, then
            // each update decrements its native pulse, including this one.
            foreach(name in buttons) {
                if(device[name]==1)this[name]=3;
                if(this[name]>0)--this[name];
            }
            ::UpdateCommandHistory(command,device,direction);
        }};
    return command;
};
