from app.experiment import Experiment


def main():
    exp = Experiment()
    exp.orchestrate(ngen=5)
    exp.export_generation_best_routes('best_routes_generated')


if __name__ == "__main__":
    main()
