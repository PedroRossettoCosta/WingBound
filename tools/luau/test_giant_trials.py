"""T-095. Exercise the real trial and client cues through the bond hold."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_trial as trial


class GiantGame(trial.Game):
    def spawn(self, name, spot):
        field = self.dragons["Fields"][name]
        if not field.get("back"):
            return super().spawn(name, spot)
        dragon = super().spawn(name, spot + trial.V3(0, 0, field["stand"]))
        dragon.attr.update(BackHeight=field["back"], FlightTimeScale=(field["motion"]/1.08)**0.5)
        return dragon


for index in (6, 4, 1):
    game = GiantGame(index, 1, trial.Bot(seed=1, mode="good"))
    bonded = []
    game.modules["DragonService"]["giveDragon"] = lambda player, name: bonded.append(name)
    game.start_client()
    result = game.play(bond=True)
    assert result[0] == "Bonded" and len(bonded) == 1, (index, result, bonded)
    signs = sum(row[0] == "danger" for row in game.log)
    assert bool(signs) == (index != 1)
    print(bonded[0], result, signs, "danger signs")
