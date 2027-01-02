from rorapp.classes.concession import Concession
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.effects.helpers.cold.destroy_concession import destroy_concession
from rorapp.helpers.cold.enemy_leader_dies import resolve_enemy_leader_dies
from rorapp.helpers.hot.statesman import statesman_in_play
from rorapp.helpers.hot.text import format_list, possessive
from rorapp.models import EnemyLeader, Game, Log, Senator, War

TAX_FARMERS_BY_ROLL = {
    1: Concession.LATIUM_TAX_FARMER,
    2: Concession.ETRURIA_TAX_FARMER,
    3: Concession.SAMNIUM_TAX_FARMER,
    4: Concession.CAMPANIA_TAX_FARMER,
    5: Concession.APULIA_TAX_FARMER,
    6: Concession.LUCANIA_TAX_FARMER,
}


class PuttingRomeInOrderEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.FORUM
            and game_state.game.sub_phase == Game.SubPhase.PUTTING_ROME_IN_ORDER
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)
        evil_omens_level = game.count_effect(GameEffect.EVIL_OMENS)

        cls._destroy_tax_farmers(game, random_resolver)

        revived_concessions = []
        for concession in game.get_destroyed_concessions():
            roll = random_resolver.roll_dice() - evil_omens_level
            if roll >= 5:
                game.remove_destroyed_concession(concession)
                game.add_concession(concession)
                revived_concessions.append(concession.display_name)
        if revived_concessions:
            subject = (
                f"The {revived_concessions[0]} Concession was"
                if len(revived_concessions) == 1
                else f"The {format_list(revived_concessions)} Concessions were"
            )
            Log.create_object(
                game_id,
                f"{subject} restored and can be awarded again.",
            )

        dead_senator_list = list(
            Senator.objects.filter(game=game_id, alive=False, family=True)
        )

        for senator in dead_senator_list:
            roll = random_resolver.roll_dice() - evil_omens_level
            if roll >= 5:
                previous_name = possessive(senator.display_name)
                senator.generation += 1

                # A family card that appears joins its statesman (1.07.312)
                statesman = statesman_in_play(
                    Senator.objects.filter(game=game_id), senator.code
                )
                if statesman:
                    statesman.family = True
                    statesman.generation = senator.generation
                    statesman.save()
                    senator.delete()
                    Log.create_object(
                        game_id,
                        f"{previous_name} heir joined {statesman.display_name}.",
                    )
                    continue

                senator.alive = True
                senator.curia_position = None
                senator.save()
                Log.create_object(
                    game_id,
                    f"{previous_name} heir {senator.display_name} became an Unaligned senator.",
                )

        inactive_leaders = list(EnemyLeader.objects.filter(game=game_id, dead=False, active=False))
        dead_leaders = []
        for leader in inactive_leaders:
            roll = random_resolver.roll_dice() - evil_omens_level
            if roll >= 5:
                dead_leaders.append(leader.name)
                leader.dead = True
                leader.save(update_fields=["dead"])
        if dead_leaders:
            Log.create_object(
                game_id,
                f"Enemy leader{' ' if len(dead_leaders) == 1 else 's '}{format_list(dead_leaders)} died.",
            )

        leaders = list(EnemyLeader.objects.filter(game=game_id, dead=False))
        if game.era_ends:
            game.sub_phase = Game.SubPhase.ERA_ENDS
        elif game.has_effect(GameEffect.ENEMY_LEADER_DIES) and len(leaders) > 1:
            game.sub_phase = Game.SubPhase.ENEMY_LEADER_DIES
        else:
            if game.has_effect(GameEffect.ENEMY_LEADER_DIES) and leaders:
                resolve_enemy_leader_dies(game, leaders[0], random_resolver)
            game.remove_effect(GameEffect.ENEMY_LEADER_DIES)
            game.phase = Game.Phase.POPULATION
            game.sub_phase = Game.SubPhase.START
        game.save()
        return EffectResult()

    @classmethod
    def _destroy_tax_farmers(cls, game: Game, random_resolver: RandomResolver) -> None:
        if not War.objects.filter(
            game=game.id, series_name="Punic", index=1, status=War.Status.ACTIVE
        ).exists():
            return

        causes = ["The 2nd Punic War"]
        # Hannibal rolls only while the 2nd Punic War is active (1.07.8)
        if EnemyLeader.objects.filter(
            game=game.id, name="Hannibal", dead=False, active=True
        ).exists():
            causes.append("Hannibal")

        for cause in causes:
            # Evil omens do not modify these rolls (1.07.8)
            concession = TAX_FARMERS_BY_ROLL[random_resolver.roll_dice()]
            destroyed, holder = destroy_concession(game, concession)
            if not destroyed:
                continue
            if holder:
                text = f"{cause} destroyed the {concession.display_name} Concession held by {holder.display_name}."
            else:
                text = f"{cause} destroyed the unawarded {concession.display_name} Concession."
            Log.create_object(game.id, text)
