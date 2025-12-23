from .track import Track
from .object import Object

import pandas as pd



class Experiment:
    def __init__(self, n_objects=10, dt=0.01, pick_top_percent=0.2, track_name: str = 'default'):
        self.dt = dt  # time step in seconds
        self.n_objects = n_objects
        self.generation = 0
        self.new_objects_per_gen = 0.2
        self.pick_top_percent = pick_top_percent
        self.track = Track(name=track_name)

        # Records
        self.record_cols = ['gen', 'id', 'score', 'config', 'object']
        self.latest_gen = None
        self.latest_gen_df = None
        self.all_gens_df = []

        self.latest_id = 0
        # lineage edges between generations: (src_gen, src_id, dst_gen, dst_id)
        self.lineage_edges = []
    

    def orchestrate(self, ngen=100):
        while self.generation < ngen:
            self.setup_nextgen()
            self.simulate()
            self.learn()

            print(f'Gen {self.generation}: Best score {self.latest_gen_df["score"].max():.2f}, median {self.latest_gen_df["score"].median():.2f}')
    

    def make_id(self):
        self.latest_id += 1
        return self.latest_id

    
    def setup_nextgen(self):
        self.generation += 1
        if self.generation == 1:
            # Create pure random objects
            self.objects = [Object(dt=self.dt, track=self.track, id=self.make_id()) for _ in range(self.n_objects)]
        else:
            # A dose of purely new objects. We never know :)
            n_new = max(1, int(self.n_objects * self.new_objects_per_gen))
            self.objects = [Object(dt=self.dt, track=self.track, id=self.make_id()) for _ in range(n_new)]

            # Create new objects based on best performers from last generation
            n_top = max(2, int(self.n_objects * self.pick_top_percent))
            top_performers = self.latest_gen_df.sort_values(by='score', ascending=False).iloc[:2]['object'].to_list()
            self.objects += top_performers.copy()

            # Add continuation edges for top performers into the new generation
            src_gen = self.generation - 1
            for tp in top_performers:
                self.lineage_edges.append((src_gen, tp.id, self.generation, tp.id))

            # Create new mutated objects
            while len(self.objects) < self.n_objects:
                parent_obj = top_performers[len(self.objects) % n_top]
                new_object = Object(dt=self.dt, track=self.track, id=self.make_id(), mutate_from=parent_obj)
                self.objects.append(new_object)
                self.lineage_edges.append((src_gen, parent_obj.id, self.generation, new_object.id))  # Add lineage
        
        print(f'Setup generation {self.generation} with {len(self.objects)} objects:')
        for obj in self.objects:
            print(f'  Object ID {obj.id}, Config: {obj.config.values}')
    

    def simulate(self):
        # print(f'Starting simulation for generation {self.generation}')
        for obj in self.objects:
            obj.go()


    def learn(self):
        self.latest_gen = [(self.generation, object.id, self.get_score(object), object.config, object) for object in self.objects]
        self.all_gens_df += self.latest_gen
        self.latest_gen_df = pd.DataFrame(self.latest_gen, columns=self.record_cols)
    

    def get_score(self, object: Object):
        # Base score: progress along the track minus distance to end and time penalty
        progress = self.track.track.project(object.position)/self.track.track.length
        end_dist = self.track.track.interpolate(self.track.track.length).distance(object.position)
        time_penalty = len(object.position_h) * 0.01

        # Cumulative off-track penalty: only the portion beyond 1.5 distance counts
        threshold = 1.5
        excess_sum = 0.0
        for p in getattr(object, 'position_h', []):
            d = self.track.track.distance(p)
            if d > threshold:
                excess_sum += (d - threshold)**2
        # Scale by dt to approximate continuous accumulation over time
        offtrack_penalty = excess_sum * object.dt * 0.01

        score = progress - end_dist - time_penalty - offtrack_penalty
        return score
    

    def close(self, fname:str|None = None):
        self.all_gens_df = pd.DataFrame(self.all_gens_df, columns=self.record_cols)

        if fname is not None:
            self.export_generation_best_routes(fname)
    
    
    def export_generation_best_routes(self, fname: str):
        if len(self.all_gens_df) == 0:
            print('No data to export: run orchestrate() or learn() first.')
            return
        
        best_objects = self.all_gens_df.loc[self.all_gens_df.groupby('gen')['score'].idxmax()]
        best_objects_coords = []
        for _, row in best_objects.iterrows():
            coords = [(row['gen'], row['id'], pt.x, pt.y) for pt in getattr(row['object'], 'position_h')]
            best_objects_coords += coords
        
        consolidated_df = pd.DataFrame(best_objects_coords, columns=['gen', 'id', 'x', 'y'])
        filename = f'{fname}.xlsx'
        consolidated_df.to_excel(filename, index=False)
        print(f'Exported best routes for all generations -> {filename}')
        
    



    