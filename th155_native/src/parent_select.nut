// The calibrated battle entry starts at count861, after character selection.
// Reconstruct its parent from the same match metadata, retaining real cursor
// instances thereafter. This is not an input replay of the earlier menus.
return function(metadata) {
    ::NativeSelect <- dofile("/select_host.nut")();
    local selection=::menu.character_select;
    selection.Initialize(1,metadata.difficulty);
    local position=function(cursor,id) {
        foreach(y,row in selection.character_map_current)foreach(x,value in row)
            if(value==::character_name[id]){cursor.x=x;cursor.y=y;return;}
        throw "match character missing from selection map";
    };
    foreach(i,team in selection.t) {
        team.cursor_master.val=::character_name.find(metadata.master_name[i]);
        team.cursor_slave.val=::character_name.find(metadata.slave_name[i]);
        team.cursor_spell.val=metadata.spell[i];
        team.cursor_color_master.val=metadata.master_color[i];
        team.cursor_color_slave.val=metadata.slave_color[i];
        position(team.cursor_center,team.cursor_master.val);
        position(team.cursor_center_slave,team.cursor_slave.val);
        team.state=selection.SelectEnd;
    }
    // A cursor selects a stage family; stage_index chooses its actual variant.
    foreach(index,family in selection.stage)if(family!=99) {
        local variant=selection.stage_table[family].find(metadata.background_id);
        if(variant!=null) {
            selection.cursor_stage.val=index;selection.stage_index[family]=variant;
            break;
        }
    }
    selection.prev_stage=selection.cursor_stage.val;
    foreach(page,list in selection.bgm)foreach(index,id in list)if(id==metadata.bgm_id) {
        selection.bgm_page=page;selection.cursor_bgm.SetItemNum(list.len());selection.cursor_bgm.val=index;
    }
    selection.Update=selection.UpdateBgmSelect;
    // BeginBattle lines833/834 lock the selected system devices before its
    // Suspend callback. Recreate that keyboard ownership for this entry too.
    local device=::input.CreateSystemInputDevice(-1);
    selection.device[0]=device;selection.device_id[0]=-1;
    selection.device_stage.Append(device);device.Lock();
    selection.Suspend();
    // Retail battle creation seeds logic after the menu has been suspended.
    srand(metadata.seed);rand();
    return ::NativeSelect;
};
