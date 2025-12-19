from .track import Track
from .object import Object

import pandas as pd



class Experiment:
    def __init__(self, n_objects=10):
        self.dt = 0.01  # time step in seconds
        self.n_objects = n_objects
        self.generation = 0
        self.pick_top_percent = 0.2
        self.track = Track()

        self.all_objects_created = None
        self.latest_id = 0
    

    def orchestrate(self, ngen=100):
        while self.generation < ngen:
            self.setup_nextgen()
            self.simulate()
            self.learn()

            latest_gen_df = self.all_objects_created[self.all_objects_created['gen'] == self.generation]
            print(f'Gen {self.generation}: Best score {latest_gen_df["score"].max():.2f}, median {latest_gen_df["score"].median():.2f}')
    

    def make_id(self):
        self.latest_id += 1
        return self.latest_id

    
    def setup_nextgen(self):
        self.generation += 1
        if self.generation == 1:
            self.objects = [Object(dt=self.dt, track=self.track, id=self.make_id()) for _ in range(self.n_objects)]
        else:
            # Create new objects based on best performers from last generation
            self.objects = []
            n_top = max(2, int(self.n_objects * self.pick_top_percent))
            prev_gen_sorted = sorted(
                self.latest_generation_scores,
                key=lambda x: x[3],
                reverse=True
            )
            top_performers = [feat[-1] for feat in prev_gen_sorted[:n_top]]
            self.objects = top_performers.copy()

            while len(self.objects) < self.n_objects:
                parent_profile = top_performers[len(self.objects) % n_top].parameter_profile
                new_object = Object(dt=self.dt, track=self.track, id=self.make_id(), mutate_from=parent_profile)
                self.objects.append(new_object)
    

    def simulate(self):
        # print(f'Starting simulation for generation {self.generation}')
        for obj in self.objects:
            obj.go()


    def learn(self):
        self.latest_generation_scores = [(self.generation, object.id, object.parameter_profile, self.get_score(object), object) for object in self.objects]
        if self.all_objects_created is not None:
            self.all_objects_created = pd.concat(
                [
                    self.all_objects_created,
                    pd.DataFrame(
                        self.latest_generation_scores,
                        columns=['gen', 'id', 'prm_profile', 'score', 'object']
                        )
                ],
                ignore_index=True
            )
        else:
            self.all_objects_created = pd.DataFrame(
                self.latest_generation_scores,
                columns=['gen', 'id', 'prm_profile', 'score', 'object']
                )
    

    def get_score(self, object: Object):
        # Score could be based on how far along the track the object got
        score = (
            self.track.track.project(object.position)/self.track.track.length
            - self.track.track.interpolate(self.track.track.length).distance(object.position)
            - len(object.position_h) * 0.01  # penalize for time taken
        )
        return score
    
    def export_generation_best_routes(self, base_name: str):
        """
        Export the best route for each generation to a single CSV file.
        
        Writes one consolidated file named "{base_name}.csv" with columns
        [gen, x, y], where each row is a point from the best-scoring object's
        route for that generation.
        """
        if self.all_objects_created is None or self.all_objects_created.empty:
            print('No data to export: run orchestrate() or learn() first.')
            return
        
        rows = []
        gens = sorted(self.all_objects_created['gen'].unique())
        for gen in gens:
            gen_df = self.all_objects_created[self.all_objects_created['gen'] == gen]
            if gen_df.empty:
                continue
            best_idx = gen_df['score'].idxmax()
            best_row = gen_df.loc[best_idx]
            best_obj: Object = best_row['object']

            # Normalize route points to (x, y) and include generation
            for pt in getattr(best_obj, 'position_h', []):
                try:
                    # Shapely Point
                    x, y = pt.x, pt.y
                except AttributeError:
                    # Tuple/list like (x, y)
                    x, y = float(pt[0]), float(pt[1])
                rows.append({'gen': gen, 'x': x, 'y': y})

        consolidated_df = pd.DataFrame(rows, columns=['gen', 'x', 'y'])
        filename = f"{base_name}.csv"
        consolidated_df.to_csv(filename, index=False)
        print(f'Exported best routes for all generations -> {filename}')
        
    



    