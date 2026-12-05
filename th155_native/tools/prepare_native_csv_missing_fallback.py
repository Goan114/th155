"""Patch the missing-CSV return contract; inherit only verified immutable resources."""
import argparse, hashlib, json, os, shutil
from pathlib import Path
from check_native_story_flow import ROOT, sha, write
from native_replay_workspace import Lease, PRIVATE

OLD = b'    ::manbow.LoadCSVtoArray <- function(path,rows) {foreach (cost in cards[path]) rows.append({sp=cost});};'
NEW = b'''    ::manbow.LoadCSVtoArray <- function(path,rows) {
        if(!(path in cards))return false;
        foreach (cost in cards[path])rows.append({sp=cost});
        return true;
    };'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['base', 'verified-cache', 'workspace', 'output', 'proof']:
        p.add_argument('--'+name, type=Path, required=True)
    a = p.parse_args()
    base, out, workspace = a.base.resolve(), a.output.resolve(), a.workspace.resolve()
    assert out.is_relative_to(ROOT/'build/native') and not out.exists()
    assert workspace.is_relative_to(ROOT/'sandbox') and not a.proof.exists()
    manifest = json.loads((base/'manifest.json').read_text('utf8'))
    base_pin = sha(base/'manifest.json')
    verified_plan = json.loads((a.verified_cache/'plan.json').read_text('utf8'))
    assert verified_plan['ready'] and Path(verified_plan['source_assets']) == base
    assert verified_plan['manifest_sha256'] == base_pin
    original = (base/'gauge_host.nut').read_bytes()
    assert hashlib.sha256(original).hexdigest() == manifest['gauge_host.nut']
    assert original.count(OLD) == 1
    replacement = original.replace(OLD, NEW)
    out.mkdir()
    for entry in os.scandir(base):
        if not entry.is_file() or entry.name in {'gauge_host.nut', 'manifest.json'}:
            continue
        if entry.name in PRIVATE:
            shutil.copyfile(entry.path, out/entry.name)
        else:
            os.link(entry.path, out/entry.name)
    (out/'gauge_host.nut').write_bytes(replacement)
    changed = dict(manifest)
    changed['gauge_host.nut'] = sha(out/'gauge_host.nut')
    write(out/'manifest.json', changed)
    previous = a.proof.with_name(a.proof.stem+'-previous-workspace.json')
    lease = Lease(workspace, base)
    try:
        shutil.copyfile(workspace/'plan.json', previous)
        old_plan = json.loads(previous.read_text('utf8'))
        for name in ['gauge_host.nut', 'manifest.json']:
            temp = lease.bank/(name+'.generation-new')
            shutil.copyfile(out/name, temp)
            os.replace(temp, lease.bank/name)  # replace owned links, never write through them
        new_plan = dict(old_plan, source_assets=str(out), manifest_sha256=sha(out/'manifest.json'),
                        generation_parent_plan_sha256=sha(previous), generation_preparation=str(a.proof))
        temp = workspace/'plan.generation-new.json'
        write(temp, new_plan)
        os.replace(temp, workspace/'plan.json')
    finally:
        lease.close()
    assert sha(base/'manifest.json') == base_pin and (base/'gauge_host.nut').read_bytes() == original
    write(a.proof, dict(passed=True, scope=__doc__, output=str(out.relative_to(ROOT)),
                       base=str(base.relative_to(ROOT)), base_manifest_sha256=base_pin,
                       manifest_sha256=sha(out/'manifest.json'), changed_resources=['gauge_host.nut'],
                       inherited_resources='Hard links to the unchanged, previously fully verified base.',
                       verified_base_cache_plan_sha256=sha(a.verified_cache/'plan.json'),
                       previous_workspace_plan=str(previous), previous_workspace_plan_sha256=sha(previous),
                       workspace=str(workspace), workspace_plan_sha256=sha(workspace/'plan.json'),
                       original_base_unchanged=True, fabricated_CSV_tables=0,
                       actor_scene_or_outcome_assignments=False, natural_flow_accepted=False,
                       preparer_sha256=sha(Path(__file__))))
    print(json.dumps(dict(passed=True, changed_resources=['gauge_host.nut'], output=str(out))))


if __name__ == '__main__':
    main()
