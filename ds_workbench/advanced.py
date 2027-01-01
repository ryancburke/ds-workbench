"""Lower-level experiment, follow-up, revision and custody APIs.

The same functions remain importable from ds_workbench. List optional assistant
modules in skill_names. Loading a skill may require its optional dependencies.
"""
import ds_workbench as _ds

skill_names = tuple(sorted(_ds._SKILLS))
__all__ = sorted(set(_ds.__all__) - _ds._NOTEBOOK - _ds._FRAMES - _ds._LOCAL - set(skill_names) - {"start", "WorkflowSession"})


def __dir__():
    return [*__all__, "skill_names"]


def __getattr__(name):
    if name not in __all__:
        raise AttributeError(name)
    return getattr(_ds, name)
