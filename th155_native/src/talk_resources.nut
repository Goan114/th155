// Original actor.nut LoadAnimationData executes unchanged. Its parent default
// is false; supply it explicitly because this independent closure has no parent.
local files=dofile("/talk-animation-files.nut");
local originalLoader=loadfile("/animation-loader.bin");
::manbow.LoadJSONtoTable <- function(path,destination) {
    foreach(key,value in dofile(files[path]))destination[key] <- value;
    return true;
};
return function(path,byID=false) {return originalLoader.call(this,path,byID);};
