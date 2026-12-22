"""Makes the Panda3D extension modules importable on iOS.

iOS only loads code that is signed, and the signing tools sign Mach-O files in <App>.app/Frameworks (as .dylib),
not loose .so files next to the Python sources. So the modules live in Frameworks as pymod_<name>.dylib and this
meta-path finder maps `panda3d.<name>` to them.
"""
import importlib.abc
import importlib.machinery
import importlib.util
import os
import sys

_MODULES = ("core", "direct", "physics", "fx", "interrogatedb", "ode", "egg", "vision", "skel", "ai", "bullet")


class _Finder(importlib.abc.MetaPathFinder):
    def __init__(self, frameworks):
        self.frameworks = frameworks

    def find_spec(self, name, path=None, target=None):
        # stdlib extension modules, moved to Frameworks as ext_<name>.dylib so that they get signed
        if "." not in name:
            lib = os.path.join(self.frameworks, "ext_%s.dylib" % name)
            if os.path.exists(lib):
                loader = importlib.machinery.ExtensionFileLoader(name, lib)
                return importlib.util.spec_from_file_location(name, lib, loader=loader)
            return None
        if not name.startswith("panda3d."):
            return None
        short = name.split(".", 1)[1]
        if short not in _MODULES:
            return None
        lib = os.path.join(self.frameworks, "pymod_%s.dylib" % short)
        if not os.path.exists(lib):
            return None
        loader = importlib.machinery.ExtensionFileLoader(name, lib)
        return importlib.util.spec_from_file_location(name, lib, loader=loader)


def install(frameworks):
    if not any(isinstance(f, _Finder) for f in sys.meta_path):
        sys.meta_path.insert(0, _Finder(frameworks))


def check_physics():
    """Exercise real ODE bindings before loading any physics-dependent game code."""
    from panda3d.ode import OdeBody, OdeMass, OdeWorld
    world = OdeWorld()
    world.setGravity(0, 0, -9.8)
    body = OdeBody(world)
    mass = OdeMass()
    mass.setSphereTotal(1, 0.5)
    body.setMass(mass)
    body.setPosition(0, 0, 10)
    try:
        world.quickStep(0.1)
        if not 0 < body.getPosition().z < 10:
            raise RuntimeError("ODE simulation did not advance; reinstall the native app.")
    finally:
        body.destroy()
        world.destroy()
    return "ODE gravity simulation OK"
