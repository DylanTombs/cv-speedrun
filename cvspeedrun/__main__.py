import sys

if __name__ == "__main__":
    try:
        if sys.argv[1:2] == ["osc"]:
            from .osc.bridge import main
            main(sys.argv[2:])
        elif sys.argv[1:2] == ["prepare"]:
            from .offline.prepare import main
            main(sys.argv[2:])
        else:
            from .app import run
            run()
    except KeyboardInterrupt:
        pass
