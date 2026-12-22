import gc

import pytest

from arrow import locales

_TEMPORARY_LOCALE_NAMES = ("zz", "zz-latn")


def _register_temporary_locale():
    # Same shape as the subclasses defined in TestCustomLocale: a ``Locale``
    # subclass whose definition scope is a single call.
    class TemporaryLocale(locales.Locale):
        names = list(_TEMPORARY_LOCALE_NAMES)

    assert issubclass(TemporaryLocale, locales.Locale)


def _discard_temporary_locale_registrations():
    for name in _TEMPORARY_LOCALE_NAMES:
        try:
            del locales._locale_map[name]
        except (AttributeError, KeyError, TypeError):
            pass


def test_locale_registry_does_not_leak_discarded_locale_subclasses():
    """A ``Locale`` subclass that is no longer referenced must not stay registered.

    ``Locale.__init_subclass__`` registers every subclass in the global
    ``locales._locale_map``. Tests define locale subclasses inside a function
    (see ``TestCustomLocale``), so a registry that keeps such a subclass alive
    lets it leak into whichever test runs next: ``TestLocaleValidation`` then
    walks the leaked, untranslated locale and fails, which is what happens as
    soon as the test order changes (e.g. with ``pytest-randomly`` installed).

    Only live locale classes -- those the suite still references -- may be
    resolvable through the registry.
    """
    assert "zz" not in locales._locale_map
    assert "zz-latn" not in locales._locale_map

    try:
        _register_temporary_locale()

        # Nothing references the throwaway subclass anymore except the registry
        # itself, so a registry that does not retain locale classes must drop it.
        for _ in range(3):
            gc.collect()

        assert "zz" not in locales._locale_map
        assert "zz-latn" not in locales._locale_map

        with pytest.raises(ValueError):
            locales.get_locale("zz")

        with pytest.raises(ValueError):
            locales.get_locale("zz-latn")
    finally:
        # Keep the throwaway locale out of the rest of the test suite no matter
        # how the registry is implemented.
        _discard_temporary_locale_registrations()
