def main(argv=None) -> None:
    import argparse

    parser = argparse.ArgumentParser(
        prog="goose-plotter",
        description="GOOSE, the Graphical Oscillation Observation Software Environment.",
    )
    parser.add_argument(
        "--install-desktop",
        action="store_true",
        help="add GOOSE Plotter to the system's app menu, with its icon, and exit",
    )
    args = parser.parse_args(argv)
    if args.install_desktop:
        from goose_plotter import desktop

        print(f"Installed {desktop.NAME}: {desktop.install()}")
        return

    from goose_plotter.plotter import Plotter

    Plotter().mainloop()
