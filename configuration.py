from json import loads, JSONDecodeError


class Configuration:
    """Holds the game settings shared across the project.

    Settings live in a class-level dict, so they are read directly from
    the class without creating an instance. Call `load_config` once at
    startup to override the defaults from `config.json`.

    Attributes:
        specs: Mapping of setting names to integer values. Defaults are
            lives, points_per_pacgum, points_per_super_pacgum,
            points_per_ghost, seed and level_max_time (in seconds).
    """

    specs: dict[str, int] = {
        "lives": 3,
        "points_per_pacgum": 10,
        "points_per_super_pacgum": 50,
        "points_per_ghost": 200,
        "level_max_time": 150
    }

    @classmethod
    def load_config(cls, file_name: str) -> None:
        """Load settings from config.json into `specs`.

        Reads config.json from the current working directory. Keys are
        lowercased, and only integer values are applied; anything else
        is ignored. If the file is missing or contains invalid JSON, a
        message is printed and the default values are used.
        """

        data = ''
        config = dict()

        try:
            with open(file_name, 'r') as file:

                lines = file.readlines()
                for i in range(len(lines)):

                    line = lines[i].strip(' \n')

                    if '#' in line:

                        if line[0] == '#':
                            continue

                        line = lines[i].split('#')[0]

                    data += line.lower()

                config = loads(data)

        except FileNotFoundError:
            print("Config file doesn't exist. Clamping to safe defaults.")
            return
        except JSONDecodeError:
            print("Wrong JSON format in config.json."
                  " Clamping to safe defaults.")
            return

        for key in cls.specs.keys():

            try:
                value = config[key]

                if type(value) is int:

                    if value > 0:
                        cls.specs[key] = value

                    else:
                        print(f'{key} value is too low, using default')

                else:
                    print(f'Invalid type for {key} value. Should be int')

            except KeyError:
                print(f'Missing {key} pair in config file, using default.')
