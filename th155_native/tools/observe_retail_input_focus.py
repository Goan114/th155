"""Focus only isolated Xvfb windows; observe forwarded original SDK calls."""
import argparse,ctypes,json,subprocess,time
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('--playback-timeout',type=int,default=90);a=p.parse_args();a.output.mkdir()
    Path('/game/draw-capture.timeline').touch();Path('/game/draw-capture.inject').touch()
    log=Path('/game/retail-replay-state.tsv')
    def sample():
        if not log.exists():return None
        lines=log.read_text('ascii').splitlines()
        for line in reversed(lines):
            v=line.split()
            if len(v)==6 and v[0]=='INPUT_FOCUS':return dict(tick=int(v[1]),window=int(v[2],16),foreground=int(v[3],16),active=int(v[4]),background=int(v[5]))
        return None
    def wait_for(predicate,seconds=30):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            row=sample()
            if row and predicate(row):return row
            time.sleep(.1)
        raise TimeoutError('Original SDK/focus observation not reached: '+str(sample()))
    # Keep a non-Wine X11 helper window alive on the private virtual display.
    x=ctypes.CDLL('libX11.so.6');ptr=ctypes.c_void_p;ulong=ctypes.c_ulong;integer=ctypes.c_int;uint=ctypes.c_uint
    x.XOpenDisplay.restype=ptr;x.XOpenDisplay.argtypes=[ctypes.c_char_p]
    x.XDefaultRootWindow.restype=ulong;x.XDefaultRootWindow.argtypes=[ptr]
    x.XCreateSimpleWindow.restype=ulong;x.XCreateSimpleWindow.argtypes=[ptr,ulong,integer,integer,uint,uint,uint,ulong,ulong]
    x.XStoreName.argtypes=[ptr,ulong,ctypes.c_char_p];x.XMapWindow.argtypes=[ptr,ulong];x.XFlush.argtypes=[ptr]
    x.XDestroyWindow.argtypes=[ptr,ulong];x.XCloseDisplay.argtypes=[ptr]
    display=x.XOpenDisplay(None);assert display
    helper=x.XCreateSimpleWindow(display,x.XDefaultRootWindow(display),5,5,120,80,0,0,0)
    x.XStoreName(display,helper,b'TH155 private focus observer');x.XMapWindow(display,helper);x.XFlush(display)
    report=dict(passed=False,scope=__doc__,phases=[],SDK_results_or_input_values_modified=False,VM_writes=0)
    try:
        wait_for(lambda row:row['window']!=0)
        end=time.monotonic()+30;windows=[]
        while time.monotonic()<end:
            run=subprocess.run(['xdotool','search','--onlyvisible','--name','Antinomy of Common Flowers'],capture_output=True,text=True)
            windows=run.stdout.splitlines()
            if windows:break
            time.sleep(.2)
        assert len(windows)==1,windows
        for name,target in [('foreground',windows[0]),('background',str(helper)),('foreground_again',windows[0])]:
            subprocess.run(['xdotool','windowfocus','--sync',target],check=True)
            # XSetInputFocus alone need not reactivate a Wine window after a
            # non-Wine client owned focus. Use an ordinary private-display click.
            if name!='background':subprocess.run(['xdotool','mousemove','--window',target,'100','100','click','1'],check=True)
            active=name!='background';first=wait_for(lambda row:(row['window']==row['foreground'])==active)
            time.sleep(1.5)
            last=wait_for(lambda row:row['tick']>first['tick']+1000 and (row['window']==row['foreground'])==active)
            report['phases'].append(dict(name=name,first=first,last=last,active_delta=last['active']-first['active'],background_delta=last['background']-first['background']))
        report['passed']=all(row['active_delta'if row['name']!='background'else'background_delta']>0 for row in report['phases'])
    finally:
        x.XDestroyWindow(display,helper);x.XCloseDisplay(display)
        (a.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
