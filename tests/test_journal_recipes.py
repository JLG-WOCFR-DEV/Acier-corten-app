"""Draft changes are publications; evaluations are disposable, read-only metadata."""
import json
from pathlib import Path
import signal
import subprocess
import sys

import pytest

from oxypanel import projects, recipe, review_journal
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical_case import digest, read_json
from oxypanel.model import FutureSchema, InputError
from oxypanel.review_context import cutting_context


@pytest.fixture
def root(tmp_path):
    source = tmp_path/'source.svg'
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path fill-rule="evenodd" d="M0 0H100V200H0Z M40 20H60V50H40Z"/></svg>')
    root = tmp_path/'project'
    projects.new_project(root, source, {'panel_width_mm': 100, 'panel_height_mm': 200})
    projects.analyze_project(root)
    recipe.adopt(root)
    return root


def stored(root):
    identifier = projects.load(root)[1]['recipe_id']
    directory = root/'recipes'/identifier
    return directory, read_json(directory/'recipe.json')


def authoritative(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file()
            and ('review-journal' in p.parts or p.name in ('project.json', 'project.previous.json', 'recipe.json', 'recipe.previous.json'))}


def test_evaluation_open_and_preview_do_not_publish_or_rewrite_definition(root):
    directory, definition = stored(root)
    before = authoritative(root)
    journal = review_journal.inspect(root)
    assert definition['steps'][0]['status'] == 'pending' and definition['output_ready'] is False
    for _ in range(2):
        evaluated = recipe.evaluate(root, definition['id'])
        assert evaluated['output_ready'] is True
        assert dispatch({'operation': 'evaluate_recipe', 'path': str(root)})['recipe']['output_ready'] is True
        assert '<svg' in recipe.select_preview(root, 'step-import')['preview_svg']
    assert authoritative(root) == before and review_journal.inspect(root) == journal
    assert (directory/'evaluations'/digest(definition)/'evaluation.json').is_file()


def test_recipe_mutation_and_undo_redo_have_monotonic_epochs_without_applying_geometry(root):
    context = cutting_context(root)
    revision = projects.load(root)[1]['active_revision']
    before = review_journal.inspect(root)
    directory, original = stored(root)
    added = recipe.add_step(root, 'remove_hole', 1, {'center': [50, 35]})
    for result in (added, recipe.undo(root, -1), recipe.undo(root, 1)):
        assert result['project']['active_revision'] == revision
    after = review_journal.inspect(root)
    assert after['state'] == 'current' and after['sequence'] == before['sequence'] + 6
    assert after['epochs'] == {'cutting': before['epochs']['cutting'], 'dossier': before['epochs']['dossier'] + 3}
    assert cutting_context(root) == context and after['authorizes_export'] is False
    current = read_json(directory/'recipe.json')
    assert len(current['steps']) == 2 and len(original['steps']) == 1


@pytest.mark.parametrize('damage', ['missing', 'corrupt'])
def test_readonly_damaged_recipe_is_preserved_until_explicit_recovery(root, damage):
    directory, definition = stored(root)
    current = directory/'recipe.json'
    if damage == 'missing':
        current.unlink()
    else:
        current.write_text('{')
    before = authoritative(root)
    epoch = review_journal.inspect(root)['epochs']
    opened = dispatch({'operation': 'open_project', 'path': str(root)})
    assert opened['recipe']['status'] in ('unreadable', 'missing')
    assert authoritative(root) == before
    restored = dispatch({'operation': 'recover_recipe', 'path': str(root)})
    assert restored['recipe']['id'] == definition['id'] and restored['recipe']['output_ready'] is True
    journal = review_journal.inspect(root)
    assert journal['state'] == 'current' and journal['epochs'] == {k: v + 1 for k, v in epoch.items()}
    if damage == 'corrupt':
        assert any(p.read_text() == '{' for p in (root/'review-journal'/'transactions').glob('*/before-*.json'))


def test_recovery_refuses_future_recipe_and_unrelated_external_changes(root):
    directory, definition = stored(root)
    current = directory/'recipe.json'
    future = {**definition, 'schema_version': 2}
    current.write_text(json.dumps(future))
    before = authoritative(root)
    with pytest.raises(FutureSchema):
        recipe.recover(root)
    assert authoritative(root) == before
    current.write_text('{')
    previous = read_json(directory/'recipe.previous.json')
    previous['steps'][0]['enabled'] = False
    (directory/'recipe.previous.json').write_text(json.dumps(previous))
    before = authoritative(root)
    with pytest.raises(InputError, match='autre fichier'):
        recipe.recover(root)
    assert authoritative(root) == before


@pytest.mark.parametrize('damage', ['geometry', 'identity', 'future'])
def test_invalid_evaluation_cannot_supply_preview_or_output_ready(root, damage):
    directory, definition = stored(root)
    folder = recipe._evaluation_directory(directory, definition)
    if damage == 'geometry':
        (folder/'steps'/'step-import'/'panel-01.wkt').write_text('not WKT')
    else:
        value = read_json(folder/'evaluation.json')
        if damage == 'future':
            value['schema_version'] = 2
        else:
            value['recipe']['steps'][0]['enabled'] = False
        (folder/'evaluation.json').write_text(json.dumps(value))
    before = authoritative(root)
    summary = recipe.public_summary(root)
    assert summary['output_ready'] is False and summary['steps'][0]['status'] == 'pending'
    with pytest.raises(InputError, match='géométrie'):
        recipe.select_preview(root, 'step-import')
    assert authoritative(root) == before
    # A deliberate evaluation rebuilds disposable artifacts from the definition.
    assert recipe.evaluate(root, definition['id'])['output_ready'] is True
    assert authoritative(root) == before


@pytest.mark.parametrize('phase', ['intent', 'definition', 'project'])
def test_process_killed_during_recipe_publication_resumes_one_draft_change(root, phase):
    directory, definition = stored(root)
    before = review_journal.inspect(root)
    checkpoint = {'intent': 'intent', 'definition': 'published:' + str((directory/'recipe.json').relative_to(root)),
                  'project': 'published:project.json'}[phase]
    program = '''
import os, signal, sys
from oxypanel import recipe, review_journal
checkpoint = sys.argv[2]
def stop(phase):
    if phase == checkpoint:
        os.kill(os.getpid(), signal.SIGKILL)
review_journal._checkpoint = stop
recipe.add_step(sys.argv[1], 'remove_hole', 1, {'center': [50, 35]})
'''
    result = subprocess.run([sys.executable, '-I', '-c', program, str(root), checkpoint], cwd=Path(__file__).parents[1],
                            capture_output=True, timeout=30)
    assert result.returncode == -signal.SIGKILL, result.stderr.decode()
    assert review_journal.inspect(root)['state'] == 'pending'
    with pytest.raises(InputError):
        recipe.add_step(root, 'remove_hole', 1, {'center': [50, 35]})
    review_journal.resume(root)
    after = review_journal.inspect(root)
    assert after['state'] == 'current' and after['sequence'] == before['sequence'] + 2
    assert after['epochs'] == {'cutting': before['epochs']['cutting'], 'dossier': before['epochs']['dossier'] + 1}
    current = read_json(directory/'recipe.json')
    assert len(current['steps']) == 2 and current['steps'][1]['parameters']['center'] == [50, 35]
    assert read_json(directory/'recipe.previous.json') == definition
    assert recipe.public_summary(root)['output_ready'] is False
    recipe.evaluate(root, current['id'])
    assert recipe.public_summary(root)['output_ready'] is True
    assert review_journal.inspect(root) == after


def test_sidecar_recipe_paths_cannot_escape_or_follow_symlinks(root, tmp_path):
    project = projects.load(root)[1]
    before = authoritative(root)
    for path in ('recipes/../recipe-x/recipe.json', 'recipes/recipe-x/source.json', 'project.json'):
        with pytest.raises(InputError):
            projects.save(root, project, sidecars={path: {}})
    outside = tmp_path/'outside'
    outside.mkdir()
    (root/'recipes'/'recipe-link').symlink_to(outside, target_is_directory=True)
    with pytest.raises(InputError):
        projects.save(root, project, sidecars={'recipes/recipe-link/recipe.json': {}})
    assert authoritative(root) == before and list(outside.iterdir()) == []
