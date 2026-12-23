class Defender_Render:
    #original zonal_positions for zonal and mixed zones
    zonal_positions = [(-9, 5.5), (-3, 5.5), (3, 5.5), (9, 5.5),
                         (-6, 11), (0, 11), (6, 11), (-2, 2)]
    mixed_zones = [(-6, 5.5), (0, 5.5), (6, 5.5)]
    max_defenders = 10

    def __init__(self, pitch, defender_shape):
        self.__pitch = pitch
        self.__defender_shape = defender_shape

    def render(self, attacker_positions):
        #function to render the defenders according to selected defender shape
        self.__pitch.clear_role('Defender')
        if self.__defender_shape == 'Zonal':
            self.render_zonal(attacker_positions)
        if self.__defender_shape == 'Man marking':
            self.render_man_marking(attacker_positions)
        if self.__defender_shape == 'Mixed':
            self.render_mixed(attacker_positions)
        if self.__defender_shape == 'No defense':
            self.__pitch.clear_role('Defender')

    def place_in_zone(self, offset, depth):
        #places defender
        #computes coordinate of defender from the midpoint and sets pixel
        across = self.__pitch.get_pitch_width() / 2 + offset
        pixel_x, pixel_y = self.__pitch.to_pixels(across, depth)
        self.__pitch.draw_players(pixel_x, pixel_y, 'Defender')
        return pixel_x, pixel_y

    def mark(self, attacker_x, attacker_y):
        #places one defender 1.5 meters in front of an attacker, between the attacker and the goal
        goal_side = 1.5*self.__pitch.get_scale()
        defender_y = max(attacker_y - goal_side, self.__pitch.get_margin())
        self.__pitch.draw_players(attacker_x, defender_y, 'Defender')

    def render_zonal(self, attacker_positions):
        #if there are no attackers, nothing will be rendered
        if not attacker_positions:
            return

        #positions of attackers
        #finds the maximum and minimum for xs and ys to create a box for all attackers, so zonal defenders can be scaled to the box
        ys = [pos[1] for pos in attacker_positions]
        xs = [pos[0] for pos in attacker_positions]
        min_x = min(xs)
        max_x = max(xs)
        min_y = min(ys)
        max_y = max(ys)

        #positions of defenders, lists width and height of defender box
        dys = [pos[1] for pos in self.zonal_positions]
        min_defender_y = min(dys)
        defender_width = 18
        defender_height = 9

        #finds height and width of attacker box
        attacker_height = (max_y - min_y) / self.__pitch.get_scale()
        attacker_width = (max_x - min_x) / self.__pitch.get_scale()
        attacker_min_depth = (min_y - self.__pitch.get_margin()) / self.__pitch.get_scale()

        #finds scale to go from original defender box to the size of attacker box
        y_scale = attacker_height/defender_height
        x_scale = attacker_width/defender_width

        #clamps scale and adds an offset
        #this prevents the layout from collapsing into one dot and also spreading outside of the pitch
        #the offsets makes the defense slightly wider and deeper for a given set of inputs
        # which makes the defense cover more area
        x_scale = min(max(x_scale, 0.6), 1.5) + 0.5
        y_scale = min(max(y_scale, 0.6), 1.5) + 0.2

        # the front defender stands 1.5m goal side of the attacker nearest the goal, but never behind the goal line
        front_depth = max(attacker_min_depth - 1.5, 1)

        for offset, depth in self.zonal_positions:
            #transforms each defender
            # only the distance from the front defender is stretched, so the front defender stays where it is
            new_depth = front_depth + (depth - min_defender_y) * y_scale
            self.place_in_zone(offset * x_scale, new_depth)

    def render_mixed(self, attacker_positions):
        zone_defenders = [self.place_in_zone(offset, depth) for offset, depth in self.mixed_zones]
        cover_distance = 3*self.__pitch.get_scale()
        markers_left = self.max_defenders - len(zone_defenders)
        for attacker_x, attacker_y in attacker_positions:
            if markers_left == 0:
                break
            covered = False
            for zone_x, zone_y in zone_defenders:
                if (attacker_x - zone_x)**2 + (attacker_y - zone_y)**2 <= cover_distance**2:
                    covered = True
            if not covered:
                self.mark(attacker_x, attacker_y)
                markers_left -=1

    def render_man_marking(self, attacker_positions):
        for attacker_x, attacker_y in attacker_positions[:self.max_defenders]:
            self.mark(attacker_x, attacker_y)

    def render_zonal(self):
        for offset, depth in self.zonal_positions:
            self.place_in_zone(offset, depth)