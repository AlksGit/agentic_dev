# Connecting and binding to SOLIDWORKS

Patterns are given in Python with pywin32; the same traps exist in VBA and C# under other
names (null objects, `ref`/`out` parameters, `int` versus `double`).

## Connecting without taking the user's session

The connect calls cannot tell you whether the session is yours: an instance launched over COM
may never register in the running-object table, so `GetActiveObject` fails on a live session
and `Dispatch` then silently joins that same process. Decide from the process list.

```python
import subprocess, win32com.client

def solidworks_pids():
    out = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq SLDWORKS.exe", "/FO", "CSV", "/NH"],
        capture_output=True, text=True).stdout
    return {int(line.split('","')[1]) for line in out.splitlines() if "SLDWORKS" in line}

before = solidworks_pids()
app = win32com.client.Dispatch("SldWorks.Application")
pid = app.GetProcessID()
owned = bool(pid) and pid not in before   # no id: assume not owned
if owned:
    app.Visible = False                   # only on an instance you started
```

- Record every document the script opens or creates; close only those, at the end.
- `CloseDoc`, `CloseAllDocuments` and `ExitApp` discard unsaved work without asking.
- When owned, `ExitApp`, then wait on `pid` with a timeout, then `taskkill /PID <pid> /F`.
  A half-exited instance keeps file locks and is invisible to the attach call.
- Launch fails intermittently with "server execution failed": retry once after a few seconds.
- After launching, poll `StartupProcessCompleted` until true before opening anything.
- An instance started through COM loads no add-ins, even those set to load at start-up; load the
  ones you need with `LoadAddIn`.
- To run hidden, on an owned instance only: `UserControl = False`, then `Visible = False`
  (hiding fails while a visible document is open). Set `Frame().KeepInvisible = True` before
  activating a document, and back to `False` after. Some calls behave differently with no
  window: verify by effect.

## Standalone, add-in, Document Manager

- A standalone script (Python, an exe) runs out of process: every call crosses processes.
  `CommandInProgress = True` around a batch cuts the overhead; it does nothing in an add-in.
- Also turn off `ActiveView.EnableGraphicsUpdate` and `FeatureManager.EnableFeatureTree` during
  long builds; restore them in a `finally`, or the user gets a frozen view.
- An add-in runs in process and is faster, but must be installed and registered; reserve it for
  tools that live inside the user's session.
- The Document Manager API (`SwDocumentMgr`) reads and writes properties, configurations and
  references without SOLIDWORKS. It needs a licence key requested from the vendor, kept out of
  the repository; it cannot open files newer than its key, and it cannot build geometry.

## Early binding: the fix for "member not found"

Late binding hides whole interfaces (assembly methods, the equation manager, an edge's curve)
and gives some members as properties, others as methods. Before concluding the API cannot do
something, generate early bindings from the type library file.

- `gencache.EnsureDispatch` on the running object may refuse with a message that looks final.
  It is not: point the generator at the file instead.
- Find the file in the registry: `HKCR\SldWorks.Application\CLSID` gives the class id,
  `HKCR\CLSID\{clsid}\TypeLib` the library id, `HKCR\TypeLib\{libid}\<version>\0\win32` the
  path (`sldworks.tlb`). The version under the class is not always the file's: read it from the
  library itself.
- The constants (`swEndConditions_e`, `swMateType_e`, …) are in a separate library next to it,
  usually `swconst.tlb`. Generate it too.
- After a SOLIDWORKS upgrade the library changes: clear the generated cache (`gen_py`) and
  regenerate; a stale wrapper fails in ways that look like API changes.

```python
import pythoncom
from win32com.client import gencache

def load_typelib(path):
    lib = pythoncom.LoadTypeLib(path)
    guid, lcid, _, major, minor, _ = lib.GetLibAttr()
    return gencache.EnsureModule(guid, lcid, major, minor)

sw = load_typelib(r"<install dir>\sldworks.tlb")
swc = load_typelib(r"<install dir>\swconst.tlb")
app_eb = sw.ISldWorks(app._oleobj_)       # raw object, not the dynamic wrapper
model = sw.IModelDoc2(app.ActiveDoc._oleobj_)
```

- Hand the generated class the raw `_oleobj_`; given the dynamic wrapper it fails deep inside
  on a member of a member.
- The generic cast helper (`CastTo`) goes back through the refused path: construct the
  interface class from the generated module directly.
- Read constants by name from the generated module (`swc.constants.swEndCondBlind`).

## Argument types

| Need | Python | Symptom when wrong |
|---|---|---|
| "No object" for an object argument | `VARIANT(pythoncom.VT_DISPATCH, None)` | type mismatch naming an argument index |
| A double | `0.0`, never `0` | call returns `None`, nothing else |
| An output `long` (late binding) | `VARIANT(pythoncom.VT_BYREF \| pythoncom.VT_I4, 0)` | type error, or the application crashes |
| An output parameter (early binding) | do not pass it; it comes back in the result tuple | type error that says nothing useful |

- The null-object rule also hits small calls: the `Callout` of `SelectByID2` and the `Data`
  (a `SelectData`) of `Entity.Select4(append, data)` refuse a bare `None`.
- Late binding can return a wrong value in a by-reference argument; read outputs under early
  binding.
- `OpenDoc6` returns its errors and warnings as output parameters (`swFileLoadError_e`,
  `swFileLoadWarning_e`). An assembly can open with a missing part: check the errors, not only
  the returned document.
- Too few arguments raises a type mismatch on the first omitted one, which reads like a bad
  value in the previous one. Count parameters with `inspect.signature` on the generated
  method, never with a text search of the generated file (docstrings contain names that are not
  parameters).
- One accessor for late binding: try the member as a method, fall back to the attribute.

## Reading signatures

- Useful options sit at the end of long signatures. A swept boss can take its own circular
  profile (a flag and a diameter): no profile sketch, no plane normal to the path.
- The API keeps every generation of a method (`…2`, `…3`, `…4`, `…5`). The option you need is
  often only on the newest: check the highest-numbered version before working around a
  missing parameter.
- An end condition or option that returns nothing may be unsupported on this build: try the
  simpler form once before doubting your values.
- The help is per release year and each member page gives the release it appeared in and
  whether it is obsolete. Read the help of the installed version; a member newer than it is
  absent.
- Current members, as of recent releases: `FeatureExtrusion3`, `FeatureCut4`,
  `FeatureRevolve2` (also for revolve cuts), `CreateMate` (not `AddMate5`),
  `CreateMassProperty2` (2020 and later), `SetSystemValue3` (not `Dimension.SystemValue`),
  `GetErrorCode2` (not `GetErrorCode`).
- Files saved by a newer SOLIDWORKS do not open in an older one: generate with the oldest
  version that must read the files.

## Return values

- Most failures are a `None`, `False` or `0` with no reason. Wrap calls in a helper that raises
  with the operation's name:

```python
def must(result, what):
    if result in (None, False):
        raise RuntimeError(f"SOLIDWORKS: {what} failed")
    return result

feat = must(fm.FeatureExtrusion3(...), "extrude lid plate")
```

- Some calls return nothing on success (several `Insert…` and selection calls on some
  builds). Check those by effect: face count, body count, volume.
- `EditRebuild3` and `ForceRebuild3` have been reported to return true over rebuild errors:
  walk the features and read `GetErrorCode2` (it also says whether it is only a warning).
- After a chain of failures, debug the first call, not the last.

## Localised names

- The interface language renames default planes and some tree items; most feature names stay in
  English. Never hard-code "Front Plane".
- Find the default planes by walking the tree: the first three features of type `RefPlane` are
  front, top and right in a standard template. Or try a list of known names per language.
- A component's plane in an assembly has a compound name: `<plane>@<instance-n>@<assembly>`.
  Only the plane part is localised; the instance carries its occurrence number.

Sources: help.solidworks.com SOLIDWORKS API Help (ISldWorks GetProcessID, ExitApp,
StartupProcessCompleted, UserControl, Visible, CommandInProgress; IFrame KeepInvisible;
IModelView EnableGraphicsUpdate; IFeatureManager EnableFeatureTree; IEntity Select4; OpenDoc6;
IFeature GetErrorCode2; Standalone and Add-in Applications Overview; Document Manager Getting
Started); pywin32 GeneratedSupport docs (gencache.EnsureModule); python-win32 mailing list and
pywin32 bug 622 (VT_DISPATCH null, by-reference outputs); SOLIDWORKS user forum (rebuild return
values).
