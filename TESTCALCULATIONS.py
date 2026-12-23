from player import Player
from feature_calculation import Feature_Calculation


def make_player(x, y, role='Shooter'):
    # makes a player at a position in real pitch metres, skipping the pixel conversion
    player = Player(0, 0, role)
    player.set_real_x(x)
    player.set_real_y(y)
    return player


def check(test_name, actual, expected, tolerance=0.1):
    # decimals are rarely exactly equal, so a result counts as correct if it is within the tolerance
    if abs(actual - expected) <= tolerance:
        result = 'PASS'
    else:
        result = 'FAIL'
    print(f'{result}  {test_name}: expected {expected}, actual {actual:.2f}')


features = Feature_Calculation('scaler.pkl')

print('--- Distance ---')
check('Central, close (95, 34)', features.calculate_distance(make_player(95, 34)), 10.0)
check('Corner of playable area (52.5, 0)', features.calculate_distance(make_player(52.5, 0)), 62.55)
check('Other corner (52.5, 68)', features.calculate_distance(make_player(52.5, 68)), 62.55)
check('Edge of playable area (52.5, 34)', features.calculate_distance(make_player(52.5, 34)), 52.5)

print('--- Angle ---')
check('Corner of playable area (52.5, 0)', features.calculate_angle(make_player(52.5, 0)), 5.63)
check('Other corner (52.5, 68)', features.calculate_angle(make_player(52.5, 68)), 5.63)
check('Central, close (95, 34)', features.calculate_angle(make_player(95, 34)), 40.21)
check('Central, far (60, 34)', features.calculate_angle(make_player(60, 34)), 9.30)
check('Off-centre (95, 20)', features.calculate_angle(make_player(95, 20)), 14.52)
check('Symmetry check (95, 48)', features.calculate_angle(make_player(95, 48)), 14.52)
check('Close to goal, obtuse (104, 34)', features.calculate_angle(make_player(104, 34)), 149.44)
check('Goal line, wide (105, 10)', features.calculate_angle(make_player(105, 10)), 0.0)
check('Shooter on a post (105, 30.34)', features.calculate_angle(make_player(105, 30.34)), 0.0)

print('--- Goalkeeper distance ---')
check('Keeper far away', features.calculate_gk_distance(make_player(95, 34), make_player(60, 34, 'Goalkeeper')), 35.0)
check('Keeper on top of shooter', features.calculate_gk_distance(make_player(95, 34), make_player(95, 34, 'Goalkeeper')), 0.0)