// Execute the original result selection and command construction. Font/image
// presentation is supplied by the talk renderer separately.
return function() {
    local files=dofile("/win-csv-files.nut");
    if(!("NativeResultCSV"in getroottable())) {
    ::NativeResultCSV <- files;
    ::manbow.LoadCSV <- function(path) {
        if(!(path in files))return null;
        return NativeCSV.Load(files[path]);
    };
    ::manbow.LoadCSVtoTable <- function(path,rows) {
        if(!(path in files))return false;
        return NativeCSV.LoadTable(files[path],rows);
    };
    }
    local result={rand=::rand,command_line=[]};
    loadfile("/88126609.bin").call(result);
    return result;
};
