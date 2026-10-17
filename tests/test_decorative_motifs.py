from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import pytest
from shapely.geometry import box
from oxypanel.decorative_motifs import SPECS, build
from oxypanel.motif_catalog import read_catalog, validate_catalog, SOURCES
from oxypanel.model import InputError, Settings
from oxypanel.svg import read_svg
from oxypanel.cli import process
from oxypanel.geometry import split_panels


@pytest.mark.parametrize('identifier,title,family,summary,count', SPECS, ids=[s[0] for s in SPECS])
def test_decorative_source_topology_border_metrics_and_dxf(tmp_path,identifier,title,family,summary,count):
    row=next(r for r in read_catalog()['entries'] if r['id']=='atelier-'+identifier)
    settings=Settings(panels=count)
    path=SOURCES/row['source']
    shape=read_svg(path,settings.width_mm,settings.panel_height_mm)
    assert shape.symmetric_difference(build(identifier)).area < .01
    assert row['source']==row['thumbnail'] and row['sourceSha256']==row['thumbnailSha256']==sha256(path.read_bytes()).hexdigest()
    for panel in split_panels(shape,settings):
        border=box(0,0,900,1800).difference(box(45,45,855,1755))
        assert border.difference(panel).area < .01
        assert panel.is_valid and panel.geom_type=='Polygon'
    report=process(path,tmp_path/'report',settings)
    assert len(report['panels'])==count
    # Ramures and Canopée keep cutout tips narrower than the minimum opening.
    statuses=[p['geometry_status'] for p in report['panels']]
    assert row['expectedGeometry']==('review_required' if identifier in ('ramures','canopee') else 'checked_in_supported_scope')
    assert ('review_required' if 'review_required' in statuses else 'checked_in_supported_scope')==row['expectedGeometry']
    assert {f['code'] for p in report['panels'] for f in p['findings']} <= {'CUTOUT_TIP','CUTOUT_NECK'}
    for panel in report['panels']:
        assert panel['metrics']['metal_components']==1
        assert panel['dxf_roundtrip']['passed']
        assert panel['mechanical_status']=='not_evaluated'
    mass=sum(p['metrics']['mass_kg'] for p in report['panels'])
    assert row['reference']['massKg']==pytest.approx(mass,rel=1e-8)
    assert row['reference']['metalAreaMm2']==pytest.approx(sum(p['metrics']['metal_area_mm2'] for p in report['panels']))


@pytest.mark.parametrize('key,value',[('sourceSha256','0'*64),('panelWidthMm',800),('panels',3),('massKg',0),('openAreaPercent',999),('metalAreaMm2',float('nan')),('densityKgM3',-1),('dxfRoundtrip','true')])
def test_outdated_or_incoherent_catalog_metrics_are_refused(key,value):
    catalog=deepcopy(read_catalog())
    catalog['entries'][0]['reference'][key]=value
    with pytest.raises(InputError):validate_catalog(catalog)


def test_collection_has_twelve_distinct_designs_and_expected_families():
    rows=[r for r in read_catalog()['entries'] if r.get('collection')=='atelier']
    assert len(rows)==12 and len({r['sourceSha256'] for r in rows})==12
    assert {f:sum(r['family']==f for r in rows) for f in ('botanical','geometric','linear','triptych')}=={'botanical':4,'geometric':3,'linear':3,'triptych':2}
    assert sum(r['panels'] for r in rows)==16
