"""Overlay mainline UI hosts on an immutable native bank without replacing battle data."""
import argparse,hashlib,json,os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['base','output']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--legacy-game-mode',type=int,help='Explicit mode for old calibrated metadata lacking game_mode.')
    a=p.parse_args();manifest=json.loads((a.base/'manifest.json').read_text('utf8'))
    hosts=['session_host.nut','replay_host.nut','select_host.nut','ui_render.nut','config_host.nut','screen_fade.nut']
    hosts += [n for n in ['practice_ui_host.nut','act_ui_host.nut','tutorial_ui_host.nut','tutorial_context_host.nut','ending_host.nut']if (a.base/n).is_file()]
    replaced=set(hosts)|{'manifest.json','native-session.nut'}
    a.output.mkdir()
    for source in a.base.iterdir():
        if source.is_file()and source.name not in replaced|{'system.dat','score.dat','config.ini'}:
            os.link(source,a.output/source.name)
    for name in hosts:
        (a.output/name).write_bytes((ROOT/'src'/name).read_bytes());manifest[name]=sha(a.output/name)
    settings=(a.base/'native-session.nut').read_bytes()
    if a.legacy_game_mode is not None:
        settings=b'local settings=(function(){'+settings+b'})();if(!("game_mode"in settings.metadata))settings.metadata.game_mode <- '+str(a.legacy_game_mode).encode()+b';return settings;\n'
    (a.output/'native-session.nut').write_bytes(settings);manifest['native-session.nut']=sha(a.output/'native-session.nut')
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
    report=dict(base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json'),hosts={n:sha(a.output/n)for n in hosts},legacy_metadata_mode=a.legacy_game_mode,battle_data_replaced=False)
    (a.output/'ui-migration.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))

if __name__=='__main__':main()
