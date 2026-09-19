"""Run isolated Docker solvers with tar streams (no host bind mount required).

Only the chosen experiment folder enters the container, no network, no secrets.
The published Code_Aster image is pinned by digest and is a feasibility baseline,
not the qualified production version.
"""
import argparse
import io
import json
import re
from pathlib import Path
import subprocess
import tarfile
import time

ASTER = "simvia/code_aster@sha256:4629a21a109309bb97fbdc27d750445cc869e151e2e2ed6290f69539614e4435"


def run(folder, solver, allow_emulation=False):
    if solver == "aster" and not allow_emulation:
        platform = subprocess.run(["docker", "info", "--format", "{{.Architecture}}"],
                                  capture_output=True, text=True, check=True, timeout=15).stdout.strip()
        if platform in ("aarch64", "arm64"):
            raise RuntimeError("Cette image Code_Aster est x86 et plante sous l'émulation ARM testée. "
                               "Utiliser un moteur Docker Linux x86 natif ou CalculiX. "
                               "--allow-emulation est réservé aux essais explicites.")
    folder = Path(folder).resolve()
    chosen = ["panel.inp"] if solver == "calculix" else ["panel.comm","panel.mail","panel.export"]
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream,mode="w") as tar:
        for name in chosen:
            data = (folder/name).read_bytes()
            if name == "panel.export":
                text = data.decode()
                # Input/output file paths must point at the extracted experiment.
                lines = []
                for line in text.splitlines():
                    if line.startswith("F "):
                        parts = line.split(); parts[2] = "/tmp/oxypanel/"+parts[2]; line=" ".join(parts)
                    lines.append(line)
                data = ("\n".join(lines)+"\n").encode()
            info = tarfile.TarInfo(name); info.size=len(data); tar.addfile(info,io.BytesIO(data))
    image = "oxypanel-calculix:2.20" if solver=="calculix" else ASTER
    command = "ccx panel" if solver=="calculix" else "source /opt/activate.sh && run_aster /tmp/oxypanel/panel.export"
    shell = ("ulimit -c 0; mkdir -p /tmp/oxypanel; cd /tmp/oxypanel; tar xf -; { " + command +
        f"; }} > {solver}.log 2>&1; result=$?; printf '%s' \"$result\" > process-exit.txt; tar --exclude='core' --exclude='*.core' -cf - .")
    args = ["docker","run","--rm","-i","--network","none","--cap-drop","ALL",
        "--security-opt","no-new-privileges","--cpus","2","--memory","3g"]
    if solver == "aster": args += ["--platform","linux/amd64"]
    args += ["--entrypoint","/bin/bash",image,"-lc",shell]
    start=time.perf_counter()
    completed=subprocess.run(args,input=stream.getvalue(),capture_output=True,timeout=360)
    dest=folder/solver; dest.mkdir(exist_ok=True)
    (dest/"docker.stderr").write_bytes(completed.stderr)
    if completed.returncode:
        raise RuntimeError(f"Docker failed: {completed.stderr.decode()[-1000:]}")
    with tarfile.open(fileobj=io.BytesIO(completed.stdout),mode="r:") as tar:
        for member in tar.getmembers():
            if not member.isfile(): continue
            relative=Path(member.name)
            if relative.is_absolute() or ".." in relative.parts:
                raise RuntimeError("Unexpected archive path")
            output=dest/relative
            output.parent.mkdir(parents=True,exist_ok=True)
            output.write_bytes(tar.extractfile(member).read())
    log=(dest/f"{solver}.log").read_text(errors="replace")
    code=int((dest/"process-exit.txt").read_text())
    diagnostics = re.findall(r"^\s*--- DIAGNOSTIC JOB\s*:\s*(\S+)\s*$", log, re.MULTILINE)
    ended = "Job finished" in log if solver == "calculix" else bool(diagnostics and diagnostics[-1] in ("OK", "<I>_OK"))
    success=(code==0 and "*ERROR" not in log and ended)
    if solver == "aster":
        success = success and all((dest/name).is_file() and (dest/name).stat().st_size > 0
                                  for name in ("aster-displacements.txt", "aster-reactions.txt"))
    meta={"solver":solver,"image":image,"container_return_code":code,
        "completed_without_solver_error":success,"wall_seconds_including_container":time.perf_counter()-start,
        "status":"experimental_run_not_engineering_validation"}
    (dest/"run.json").write_text(json.dumps(meta,indent=2))
    print(json.dumps(meta))
    if not success: print(log[-5000:])
    return success


if __name__ == "__main__":
    p=argparse.ArgumentParser();p.add_argument("folder");p.add_argument("solver",choices=["calculix","aster"])
    p.add_argument("--allow-emulation",action="store_true")
    args=p.parse_args()
    try:
        raise SystemExit(0 if run(args.folder,args.solver,args.allow_emulation) else 1)
    except (RuntimeError,subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:
        print(json.dumps({"status":"failed","reason":str(exc)}))
        raise SystemExit(1)
