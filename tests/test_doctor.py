import pytest
from oxypanel import doctor


@pytest.mark.parametrize('gmsh,docker_ok,arch,aster_image,expected',[
    (False,False,'',False,'docker_unavailable'),(True,True,'linux/x86_64',False,'image_missing'),
    (True,True,'linux/aarch64',True,'native_linux_x86_required'),(True,True,'linux/x86_64',True,'available')])
def test_capabilities_remain_distinct(monkeypatch,gmsh,docker_ok,arch,aster_image,expected):
    monkeypatch.setattr(doctor.shutil,'which',lambda x:'/usr/bin/docker')
    def probe(args, **kwargs):
        if args[0] != 'docker':
            return {'available': gmsh, 'detail': 'gmsh'}
        if args[1] == 'info':
            return {'available': docker_ok, 'detail': arch}
        image_ok=aster_image if 'simvia' in args[3] else True
        return {'available':image_ok,'detail':'image'}
    monkeypatch.setattr(doctor,'probe',probe)
    result=doctor.diagnose()
    assert result['gmsh']['available']==gmsh
    assert result['docker']['available']==docker_ok
    assert result['solvers']['aster']['reason']==expected
    assert result['solvers']['calculix']['available']==docker_ok


def test_slow_probes_overlap(monkeypatch):
    import time
    monkeypatch.setattr(doctor.shutil,'which',lambda x:'/usr/bin/docker')
    def probe(args,**kwargs):
        time.sleep(.3)
        return {'available':True,'detail':'linux/x86_64' if args[:2]==['docker','info'] else 'ok'}
    monkeypatch.setattr(doctor,'probe',probe)
    started=time.perf_counter()
    result=doctor.diagnose()
    # Gmsh beside Docker, then both images together: two waits instead of four.
    assert time.perf_counter()-started<.9
    assert result['gmsh']['available'] and result['solvers']['aster']['available']

