"""Stage the nine v10.9e candidate models and test restoration of the current v10.8d release."""
import argparse
from pathlib import Path
import shutil
import tarfile
import json

from study_v10_9b_devakostha import ROOT, mesh_sha

BASE_LEDGER = 'v10.8d-production-models.sha256'
CANDIDATE_LEDGER = 'v10.9e-release-candidate.sha256'
ACTIVE = ('v10.9e','v10.8d','v10.6e')
NEXT_ARCHIVE = 'v10.5d'


def read_hashes(path):
    rows = {}
    for line in path.read_text().splitlines():
        digest, name = line.split()
        assert len(digest) == 64 and name.startswith('generated/') and name not in rows
        rows[name] = digest
    return rows


def extract(tar_path, destination, hashes):
    with tarfile.open(tar_path) as archive:
        entries = {member.name.removeprefix('./'):member for member in archive.getmembers() if member.isfile()}
        assert hashes.keys() <= entries.keys()
        for filename,digest in hashes.items():
            target = destination/filename
            target.parent.mkdir(parents=True,exist_ok=True)
            with archive.extractfile(entries[filename]) as asset, target.open('wb') as stream:
                shutil.copyfileobj(asset,stream)
            assert mesh_sha(target)==digest, target


def stage(output):
    rollback=output/'rollback'
    raw_backup=rollback/'pages-models-v10.8d.tar'
    original=ROOT/'docs'/BASE_LEDGER
    assert original.read_bytes()==(rollback/BASE_LEDGER).read_bytes()
    previous=read_hashes(original)
    assert len(previous)==9
    restored=rollback/'restored'
    extract(raw_backup,restored,previous)
    next_archive=output/'archive-v10.5d-candidate'
    next_archive.mkdir(exist_ok=True)
    retired={}
    for relative,digest in previous.items():
        if relative.startswith(f'generated/{NEXT_ARCHIVE}-'):
            target=next_archive/Path(relative).name
            shutil.copyfile(restored/relative,target)
            assert mesh_sha(target)==digest
            retired[relative]=digest
    assert len(retired)==3

    # Assemble the prospective active bundle entirely outside the GitHub Pages project.
    release=output/'release-candidate'
    release.mkdir(exist_ok=True)
    hashes={}
    verified={}
    package=release/'pages-models-v10.9e.tar'
    with tarfile.open(package,'w') as tar:
        for version in ACTIVE:
            for hyp in ('h1','h2','h3'):
                name=f'{version}-{hyp}.glb'
                relative='generated/'+name
                if version=='v10.9e':
                    export=json.loads((output/f'export-web-{hyp}.json').read_text())
                    source=output/name
                    expected=export['sha256']
                    assert export['file']==name
                else:
                    source=restored/relative
                    expected=previous[relative]
                hashes[relative]=expected
                assert mesh_sha(source)==expected, source
                entry=tarfile.TarInfo('./'+relative)
                entry.size=source.stat().st_size
                entry.mode=0o644
                with source.open('rb') as stream:
                    tar.addfile(entry,stream)
    serialized=''.join(f'{value}  {key}\n' for key,value in hashes.items())
    (release/CANDIDATE_LEDGER).write_text(serialized)
    assert len(hashes)==9 and retired.keys().isdisjoint(hashes)
    assert all(retired.get(name,hashes.get(name))==digest for name,digest in previous.items())

    # Build the ordinary viewer in a separate directory with the proposed
    # nine-model catalogue. The production source's catalogue stays as published.
    staging=output/'viewer-candidate'
    viewer=staging/'viewer'
    shutil.copytree(ROOT/'viewer',viewer,dirs_exist_ok=True,ignore=shutil.ignore_patterns('generated'))
    for name in ('package.json','package-lock.json','vite.config.js'):
        shutil.copyfile(ROOT/name,staging/name)
    (staging/'geometry').mkdir(exist_ok=True)
    name='bijamandal_v10_2_hypotheses.json'
    shutil.copyfile(ROOT/'geometry'/name,staging/'geometry'/name)
    catalogue=viewer/'model-catalog.js'
    published=catalogue.read_text()
    old='export const activeModelCatalog = releases.slice(0, 3).flatMap(releaseModels);'
    new="""export const activeModelCatalog = [
  ['v10.9e', 'sarvatobhadra reconstruction hypothesis'],
  ...releases.slice(0, 2),
].flatMap(releaseModels);"""
    assert published.count(old)==1
    catalogue.write_text(published.replace(old,new))
    extract(package,viewer,hashes)
    for folder,rows in ((restored,previous),(viewer,hashes)):
        verified[str(folder.relative_to(output))]=len(rows)
    evidence={
        'publication_status':'Local candidate staged for integrated architectural review',
        'proposed_active_versions':list(ACTIVE), 'proposed_default':'v10.9e-h1',
        'rollback_asset':'pages-models-v10.8d.tar',
        'rollback_asset_sha256':mesh_sha(raw_backup), 'candidate_asset_sha256':mesh_sha(package),
        'independently_restored_and_hash_checked':verified,
        'active_checksums':hashes, 'v10_5d_archive_candidate_checksums':retired,
    }
    (output/'release-preparation.json').write_text(json.dumps(evidence,indent=2)+'\n')


def verify_build(output):
    report_path=output/'release-preparation.json'
    evidence=json.loads(report_path.read_text())
    compiled=output/'viewer-candidate/dist'
    expected=evidence['active_checksums']
    generated={str(item.relative_to(compiled)) for item in (compiled/'generated').iterdir() if item.is_file()}
    assert generated==expected.keys()
    for name,digest in expected.items():
        assert mesh_sha(compiled/name)==digest, name
    evidence['compiled_glbs_verified']=len(generated)
    report_path.write_text(json.dumps(evidence,indent=2)+'\n')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('output',type=Path)
    cli.add_argument('--verify-build',action='store_true')
    options=cli.parse_args()
    if options.verify_build:
        verify_build(options.output)
    else:
        stage(options.output)
