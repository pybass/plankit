from plankit.cli.main import main


class TestEntryPoint:
    # The only test, a stub: plankit has no tests while it is in alpha, and pytest fails a run that collects none.
    def test_main_is_callable(self) -> None:
        """The entry point imports and is callable."""
        assert callable(main)
