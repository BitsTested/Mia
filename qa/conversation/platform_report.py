"""Offline windows job summary. Keep per-workflow and per-checkpoint identity."""
from pathlib import Path
import json
import sys
from statistics import median
from qa.conversation.report import BASE
from qa.foundation.report import distribution


def load(path):
    return json.loads(path.read_bytes())


def run(revision):
    d=BASE/'windows'/revision
    local=BASE/('first' if revision=='R1' else 'exact')
    identity=load(local/'archive.json')
    def win(key):
        value=load(d/'win'/(key+'.json'))
        assert value['checkpoint']==identity['source']
        return value
    for path in ('reg','chain'):
        stock=load(d/path/'controlled-ui.json')
        package=load(d/path/'package-report.json')
        for field in ('source','archive_sha256','archive_bytes','projection_commit','projection_tree'):
            assert package[field]==identity[field]
        assert stock['source']==identity['source'] and stock['target_version']=='0.9.6'
        assert stock['baseline_version']=='0.9.5' and stock['canonical']==identity['projection_commit']
        assert stock['published_baseline_sha256']=='44d67a87a81d4390614567e491d750c8c5bdf68ab9e02b742dc2b6bf14e54ae6'
        assert stock['unchanged_095_sprite_files']==50
        for check in ('profile_memory_isolation_verified','stock_check_updates_clicked_and_confirmed',
                      'new_window_reopened','stock_restore_confirmed','old_window_reopened',
                      'original_source_verified_after_restore','two_profiles_and_preferences_verified',
                      'candidate_sprite_bytes_verified','model_fixture_and_local_file_preserved',
                      'real_preflight_imports_verified','candidate_diagnostic_checkpoint_verified'):
            assert stock[check] is True,(path,check)
    rows=win('soak')['turns']
    assert len(rows)==30 and win('status')['passed'] and win('restart')['soak_passed']
    activation=win('activated')
    worker=win('worker')
    visible=win('window')
    note=dict(revision=identity['source'],activation_s=activation['seconds'],
              cancellation_s=worker["cancel_seconds"],ui_visible_s=visible['first_visible_s'],
              provisioned_visible_s=load(d/'chain/native-window.json')['first_visible_s'],
              soak_s=distribution(x['seconds'] for x in rows),first_internal_s=distribution(
                  x['metrics']['http_first_text_seconds'] for x in rows),
              fresh=distribution(x['metrics']['prompt_eval_count'] for x in rows),
              cached=distribution(x['metrics']['cache_n'] for x in rows),
              first10_s=distribution(x['seconds'] for x in rows[:10]),
              last10_s=distribution(x['seconds'] for x in rows[-10:]),
              starts=sorted({x["starts"] for x in rows}),rss_mib=distribution(
                  x['rss_bytes']/2**20 for x in rows),rss_change_mib=(rows[-1]['rss_bytes']-rows[0]['rss_bytes'])/2**20,
              peak_mib=max(x['peak_bytes'] for x in rows)/2**20,failures=[i for i,x in enumerate(rows) if
              x['failure'] or x['metrics']['output_rejection'] or x['metrics']['done_reason']!='stop' or x['seconds']>=60],
              keyboard_lab={})
    for variant in ['default','preload']:
        lab=win('lab-'+variant)
        note['keyboard_lab'][variant]=dict(
            first_render_ms=[t['frames'][0]['render_ms'] for t in lab['trials']],
            owner_ready_s=lab['owner_ready_s'],setup_s=lab['app_construct_s'],
            active_visible_s=[t['first_visible_s'] for t in lab['trials']],
            timer_max_ms=[t["gaps_ms"]["maximum"] for t in lab["trials"]],
            input_ms=[t["draft_ms"] for t in lab["trials"]],
            before_mib=lab["before_preload"]["rss"]/2**20,after_mib=lab["after_preload"]["rss"]/2**20,
            waveform_s=lab["clips"][0]["ready_s"],audible_s=lab["audible_s"])
    (d/'summary.json').write_text(json.dumps(note,indent=2)+'\n')
    print(revision,note['soak_s'],note['peak_mib'],note['failures'])


if __name__=="__main__":
    for item in sys.argv[1:]:
        run(item)
