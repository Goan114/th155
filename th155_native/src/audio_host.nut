// Original sound.nut owns identifiers,SE aliases,base caching and volume APIs.
// Native volume/player interfaces are adapted here. Optional prepared music
// retains the original sound-script preload/pause/fade lifecycle.
local data=dofile("/audio-files.nut"),loadCSV=::manbow.LoadCSVtoTable;
::manbow.LoadCSVtoTable=function(path,destination) {
    if(!(path in data.tables))return loadCSV(path,destination);
    foreach(key,row in data.tables[path])destination[key] <- clone row;
    return true;
};
class VolumeController {
    volume=1.0;parent_volume=1.0;children=null;
    constructor(){children=[];}
    function Add(child){children.append(child.weakref());child.SetParentVolume(volume*parent_volume);}
    function Publish(){for(local i=children.len()-1;i>=0;--i){local child=children[i];if(child==null)children.remove(i);else child.SetParentVolume(volume*parent_volume);}}
    function SetVolume(value){volume=value<0?0.0:value>1?1.0:value.tofloat();Publish();}
    function SetParentVolume(value){parent_volume=value;Publish();}
}
class SoundPlayer {
    handle=-1;volume=1.0;parent_volume=1.0;
    function Open(path){if(!(path in data.files))return false;handle=NativeAudioHost.Open(data.files[path]);return true;}
    function SetVolume(value){volume=value<0?0.0:value>1?1.0:value.tofloat();NativeAudioHost.Volume(handle,volume*parent_volume);}
    function SetParentVolume(value){parent_volume=value;NativeAudioHost.Volume(handle,volume*parent_volume);}
    function Play(cue){NativeAudioHost.Play(handle,cue);}
}
::manbow.VolumeController <- VolumeController;::manbow.SoundPlayer <- SoundPlayer;
if(NativeReplayHost.Readable("music-files.nut")) {
    local musicFiles=dofile("/music-files.nut");
    class StreamingSoundPlayer {
        handle=-1;volume=1.0;parent_volume=1.0;
        function Open(path,preview=true){
            if(!(path in musicFiles))throw "BGM track is outside the prepared native resource set: "+path;
            handle=NativeAudioHost.MusicOpen(musicFiles[path]);return true;
        }
        function SetVolume(value){volume=value<0?0.0:value>1?1.0:value.tofloat();NativeAudioHost.MusicVolume(handle,volume,parent_volume,true);}
        function SetParentVolume(value){parent_volume=value;NativeAudioHost.MusicVolume(handle,volume,parent_volume,false);}
        function Play(){NativeAudioHost.MusicCommand(handle,"play");}
        function Stop(){NativeAudioHost.MusicCommand(handle,"stop");}
        function StopBackground(){Stop();}
        function FadeBackground(milliseconds,exponent){
            if(exponent!=1.0)throw "native music fade exponent is not yet supported";
            if(milliseconds==0)Stop();else NativeAudioHost.MusicCommand(handle,"fade",milliseconds);
        }
        function GetPos(){return NativeAudioHost.MusicPosition(handle);}
    }
    ::manbow.StreamingSoundPlayer <- StreamingSoundPlayer;
    ::NativeMusicInitialized <- true;
}
::sound <- {};loadfile("/audio-sound.bin").call(::sound);
::NativeAudioPlay=::PlaySE;
::NativeAudioInitialized <- true;
