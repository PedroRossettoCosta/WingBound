# T-028: fixes after review (Engineer and Security, 2026-12-26)

Reviewed `00d9e48..c7681ac`, reading only. Findings 1 (bridge), 8 and 9 are closed. Do these on top, one commit each, before T-034 is merged.

1. **Flight** (`QuestService.luau`, Fly step). Producer's choice between the two reviews: count real airborne seconds (`Mounted` and `FlightMode` `Fly` or `Land`), need `ConfigQuest.FlightMinSeconds = 20`. Remove the 60 stud reset and `FlightArrivalRadius`. Reset the count in `restart()`. Landing anywhere at the outpost and walking to the marker must work.
2. **Lost clicks** (`CombatService.luau`, about 625 and 761-766). After a guard or dash cancels recovery, a click before `attackReadyAt` is refused and forgotten. Keep the limit, remember the click:
   ```lua
   function CombatService.requestAttack(e, attackName)
     if CombatService.startAttack(e, attackName) or isStunned(e) or isAttackLocked(e) then return end
     local left = if e.player then e.attackReadyAt - now() else 0
     if e.phase == "Idle" and (left <= 0 or e.defending) then return end
     e.bufferedAttack, e.bufferedAt = attackName, now()
     if e.phase == "Idle" then
       task.delay(left + 0.02, function()
         if _entities[e.model] == e and e.phase == "Idle" then CombatService.tryBuffered(e) end
       end)
     end
   end
   ```
   Also 0.02 s of tolerance in the `attackReadyAt` check, so a fast combo never drops a hit.
3. **Wall check** (`CombatService.luau`, about 306 and 334). Refuse a hit only if both the root ray and a second ray 2 studs higher (number in Config) are blocked. Ignore every `CombatNPC` model, dead ones too, and every player's character.
4. **Sparring partner** (`NPCService.luau`, `nextStudent`, `nearestTarget`, `runBrain`). Pass the turn after 4 s without an attack started on the current student. Skip players farther than about 20 studs from the partner's home. Numbers in Config.

Optional: remount wait 0.5 s instead of 1 s.

For Pedro: after the yard step, players can no longer stagger or parry-lock a partner, so practice there has no opening.

QA: land at the back of the courtyard and walk to the marker; heavy, guard-parry, click at once; 5-hit light combo with fast clicks; Captain fight beside the ramp; second raider behind a dead one; two students at one partner.
