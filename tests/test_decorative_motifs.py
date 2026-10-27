from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import pytest
from shapely.geometry import box
from oxypanel.decorative_motifs import SPECS, build, panel_width
from oxypanel.motif_catalog import read_catalog, validate_catalog, SOURCES
from oxypanel.model import InputError, Settings
from oxypanel.svg import read_svg
from oxypanel.cli import process
from oxypanel.geometry import split_panels


@pytest.mark.parametrize('identifier,title,family,summary,count', SPECS, ids=[s[0] for s in SPECS])
def test_decorative_source_topology_border_metrics_and_dxf(tmp_path,identifier,title,family,summary,count):
    row=next(r for r in read_catalog()['entries'] if r['id']=='atelier-'+identifier)
    width=panel_width(identifier)
    settings=Settings(panels=count,panel_width_mm=width)
    assert row['panelWidthMm']==width
    path=SOURCES/row['source']
    shape=read_svg(path,settings.width_mm,settings.panel_height_mm)
    assert shape.symmetric_difference(build(identifier)).area < .01
    assert row['source']==row['thumbnail'] and row['sourceSha256']==row['thumbnailSha256']==sha256(path.read_bytes()).hexdigest()
    for panel in split_panels(shape,settings):
        border=box(0,0,width,1800).difference(box(45,45,width-45,1755))
        assert border.difference(panel).area < .01
        assert panel.is_valid and panel.geom_type=='Polygon'
    report=process(path,tmp_path/'report',settings)
    assert len(report['panels'])==count
    for panel in report['panels']:
        # Beyond half open, the panel carries the open-area warning and nothing else.
        assert {f['code'] for f in panel['findings']} <= {'OPEN_AREA'}
        assert ('OPEN_AREA' in {f['code'] for f in panel['findings']}) == (panel['metrics']['open_area_percent'] > 50)
        assert row['expectedGeometry'] == ('review_required' if panel['findings'] else 'checked_in_supported_scope')
        # Between two posts, the metal continuous across the span carries the wind below the elastic limit.
        assert panel['metrics']['flatness']['supports']['vertical_edges']['yield_ratio'] < 1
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


def test_collection_has_twenty_distinct_designs_and_expected_families():
    rows=[r for r in read_catalog()['entries'] if r.get('collection')=='atelier']
    assert len(rows)==20 and len({r['sourceSha256'] for r in rows})==20
    assert {f:sum(r['family']==f for r in rows) for f in ('botanical','geometric','linear','triptych')}=={'botanical':6,'geometric':4,'linear':7,'triptych':3}
    assert sum(r['panels'] for r in rows)==26
    # Market formats beside the 900 mm standard: 1 800 × 1 100 and × 1 200.
    assert sorted({r['panelWidthMm'] for r in rows})==[900,1100,1200]


def test_each_variant_stays_under_45_percent_open_beside_its_original():
    rows={r['id']:r for r in read_catalog()['entries'] if r.get('collection')=='atelier'}
    for original,variant in [('ramures','ramures-dense'),('bambou','bambou-dense'),('cellules','cellules-dense'),('canopee','canopee-lattes')]:
        base,dense=rows['atelier-'+original],rows['atelier-'+variant]
        assert base['reference']['openAreaPercent']>50 and base['expectedGeometry']=='review_required'
        assert dense['reference']['openAreaPercent']<45 and dense['expectedGeometry']=='checked_in_supported_scope'
        assert (dense['family'],dense['panels'])==(base['family'],base['panels'])
