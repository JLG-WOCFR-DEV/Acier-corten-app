import pytest


def pytest_addoption(parser):
    parser.addoption('--run-docker', action='store_true', help='Exécuter les intégrations réelles des deux solveurs')
    parser.addoption('--run-campaign', action='store_true', help='Exécuter les régressions longues de maillage')


def pytest_collection_modifyitems(config, items):
    for item in items:
        if 'docker' in item.keywords and not config.getoption('--run-docker'):
            item.add_marker(pytest.mark.skip(reason='Intégration Docker explicite : --run-docker'))
        if 'campaign' in item.keywords and not config.getoption('--run-campaign'):
            item.add_marker(pytest.mark.skip(reason='Campagne explicite : --run-campaign'))
