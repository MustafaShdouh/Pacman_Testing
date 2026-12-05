from json import JSONDecodeError
from rules import DEFAULT_CONFIG, parse_config_text, resolve_config_value


class Configuration:
    """Holds the game settings shared across the project.

    Settings live in a class-level dict, so they are read directly from
    the class without creating an instance. Call `load_config` once at
    startup to override the defaults from the config file.

    The parsing and validation rules are in rules.py
    (`parse_config_text` and `resolve_config_value`), so they can be
    tested without a file. `build_config` returns the settings without
    touching `specs`, which keeps tests free of shared state.

    Attributes:
        specs: Mapping of setting names to integer values. Defaults are
            lives, points_per_pacgum, points_per_super_pacgum,
            points_per_ghost and level_max_time (in seconds).
    """

    specs: dict[str, int] = dict(DEFAULT_CONFIG)

    @staticmethod
    def build_config(file_name: str,
                     defaults: dict[str, int]) -> dict[str, int]:
        """Read a config file and return the settings to use (R19).

        Keys are lowercased, and only positive integer values are
        applied; anything else falls back to the default with a printed
        message. If the file is missing or contains invalid JSON, a
        message is printed and a copy of the defaults is returned.

        Args:
            file_name: Path of the config file.
            defaults: The value to use for each setting when the file's
                value is missing or invalid.

        Returns:
            A new dict with one value per key of `defaults`.
        """

        specs = dict(defaults)

        try:
            with open(file_name, 'r') as file:
                config = parse_config_text(file.readlines())
        except FileNotFoundError:
            print("Config file doesn't exist. Clamping to safe defaults.")
            return specs
        except JSONDecodeError:
            print("Wrong JSON format in config.json."
                  " Clamping to safe defaults.")
            return specs

        for key, default in defaults.items():
            specs[key], message = resolve_config_value(key, config, default)
            if message:
                print(message)

        return specs

    @classmethod
    def load_config(cls, file_name: str) -> None:
        """Load settings from a config file into `specs`.

        Args:
            file_name: Path of the config file.
        """

        cls.specs.update(cls.build_config(file_name, cls.specs))
