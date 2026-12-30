# Non-Private Helper Functions and Their Callers

| Function Name | Defined In | Called From |
|---|---|---|
| advance_to_hrao_disbandment_or_redistribution | rebel_maintenance.py | actions/release_rebel_legions.py |
| advance_to_next_phase | phase_transition.py | views/skip_to_next_phase.py |
| any_proposal_available | senate_proposal.py | actions/play_tribune.py |
| apply_new_alliance | new_alliance.py | actions/resolve_new_alliance.py, effects/new_alliance.py |
| apply_proposal_consequences | assassination_proposal_consequences.py | effects/resolve_assassination.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_821_consul_for_life_election_test.py |
| appoint_dictator | dictator_appointment.py | actions/appoint_dictator.py, actions/change_appointed_dictator.py, effects/dictator_appointment_resolve.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_31_dictator_appointment_test.py |
| assign_governor | elect_governor.py | effects/auto_appoint_governor.py, tests/s1_basic_game/s1_06_revenue_phase/s1_06_6_returning_governors_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_52_governor_recall_test.py |
| award_provinces_for_war | provinces.py | tests/internals/award_provinces_for_war_test.py |
| awarding_concession_proposal_available | proposal_available.py | actions/propose_awarding_concession.py, measures/award_concession.py |
| capture_user_active | analytics.py | views/auth_status.py, views/submit_action.py |
| censor_election_proposal_available | proposal_available.py | actions/nominate_censor.py |
| censor_in_rome | special_major_prosecution.py | actions/call_popular_appeal.py, effects/special_major_prosecution_appeal.py |
| clear_governorship | elect_governor.py | None |
| clear_proposal_state | clear_proposal_state.py | actions/refuse_governorship.py, actions/refuse_land_bill_sponsorship.py, actions/refuse_prosecutor_role.py, actions/refuse_risky_command.py, actions/veto_with_tribune.py, effects/resolve_motion.py |
| clear_storm_at_sea_decision | storm_at_sea.py | actions/resolve_storm_at_sea.py |
| compute_motion_description | active_motion.py | actions/veto_with_tribune.py |
| conclude_special_major_prosecution | special_major_prosecution.py | effects/cancel_special_major_prosecution.py, effects/resolve_special_major_prosecution.py, effects/special_major_prosecution_appeal.py |
| consul_for_life_proposal_available | proposal_available.py | actions/nominate_consul_for_life.py, measures/nominate_consul_for_life.py |
| consul_for_life_vote_bonus | consul_for_life.py | actions/advanced_vote.py |
| consul_for_life_vote_bonus_message | consul_for_life.py | actions/advanced_vote.py |
| consular_election_proposal_available | proposal_available.py | actions/nominate_consuls.py, effects/auto_appoint_consuls.py |
| convict | special_major_prosecution.py | effects/resolve_special_major_prosecution.py |
| count_aligned_senators_in_rome | repopulation.py | effects/repopulate_rome.py |
| count_unprosecuted_wars | game_properties.py | serializers/game.py |
| death_record | assassination_proposal_consequences.py | effects/resolve_assassination.py, effects/special_major_prosecution_appeal.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_821_consul_for_life_election_test.py |
| declare_revolt | declare_revolt.py | actions/declare_revolt.py, effects/revolution_phase_end.py, tests/s1_basic_game/s1_11_revolution_phase/s1_11_33_rebel_markers_test.py, tests/s1_basic_game/s1_11_revolution_phase/s1_11_372_revolt_fails_test.py, tests/s1_basic_game/s1_11_revolution_phase/s1_11_3_revolt_declaration_test.py |
| declaring_campaign | revolt.py | actions/declare_revolt.py, actions/lay_down_command.py, actions/sway_the_legions.py, pending_decisions/decide_whether_to_revolt.py, pending_decisions/lay_down_command.py |
| deploying_forces_proposal_available | proposal_available.py | actions/propose_deploying_forces.py |
| destroy_storm_fleets | storm_at_sea.py | actions/resolve_storm_at_sea.py |
| dictator_election_proposal_available | proposal_available.py | actions/nominate_dictator.py, measures/elect_dictator.py |
| disbanding_forces_proposal_available | proposal_available.py | actions/propose_disbanding_forces.py, measures/disband_forces.py |
| end_prosecutions | end_prosecutions.py | actions/close_prosecutions.py, actions/veto_with_tribune.py, effects/auto_close_prosecutions.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_45_end_of_prosecutions_test.py |
| faction_can_propose | senate_proposal.py | actions/close_senate.py, actions/nominate_censor.py, actions/nominate_consul_for_life.py, actions/nominate_consuls.py, actions/nominate_dictator.py, actions/nominate_governor.py, actions/propose_awarding_concession.py, actions/propose_deploying_forces.py, actions/propose_disbanding_forces.py, actions/propose_minor_prosecution.py, actions/propose_passing_land_bill.py, actions/propose_recalling_forces.py, actions/propose_reinforcing_proconsul.py, actions/propose_rejecting_rhodian_alliance.py, actions/propose_replacing_proconsul.py, actions/skip_dictator_election.py |
| faction_to_receive_senator | repopulation.py | effects/repopulate_rome.py |
| fail_revolt | fail_revolt.py | None |
| fake_resolver_from_cache | resolver_cache.py | views/submit_action.py |
| filter_chargeable_rebel_legions | rebel_maintenance.py | actions/release_rebel_legions.py |
| finish_prosecution | finish_prosecution.py | actions/call_popular_appeal.py, effects/resolve_prosecution.py |
| force_strength | force_strength.py | actions/play_statesman.py, actions/propose_reinforcing_proconsul.py, actions/release_rebel_legions.py, tests/s1_basic_game/conftest.py, tests/s1_basic_game/s1_11_revolution_phase/s1_11_37_revolt_battle_test.py, tests/s1_basic_game/s1_12_victory_conditions/s1_12_2_rebel_win_test.py |
| format_governor_proposal | governor_election.py | actions/nominate_governor.py, measures/elect_governor.py |
| format_list | text.py | actions/accept_governorship.py, actions/accept_land_bill_sponsorship.py, actions/advanced_vote.py, actions/give_speech.py, actions/propose_passing_land_bill.py, actions/refuse_governorship.py, effects/combat_phase_end.py, effects/game_over_era_ends.py, effects/initiative_roll.py, effects/mortality.py, effects/population.py, effects/putting_rome_in_order.py, effects/resolve_prosecution.py, effects/revenue.py, effects/revolution_phase_end.py, measures/deploy_forces.py, measures/raise_forces.py |
| get_assassination_participants | assassination_participants.py | actions/play_secret_bodyguard.py, effects/bodyguard_catch_reroll.py, effects/resolve_assassination.py, effects/roll_assassination_dice.py |
| get_available_concessions | game_properties.py | actions/propose_awarding_concession.py, serializers/game.py, tests/s1_basic_game/s1_11_revolution_phase/s1_11_33_rebel_markers_test.py |
| get_campaign_display_name | campaign_properties.py | actions/propose_recalling_forces.py, actions/propose_reinforcing_proconsul.py, actions/resolve_storm_at_sea.py, effects/senate_phase_end.py, measures/recall_forces.py, measures/reinforce_proconsul.py, measures/replace_proconsul.py, serializers/campaign.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_644_recall_test.py |
| get_censor_candidates_with_availability | censor_candidates.py | measures/elect_censor.py |
| get_consul_candidates_with_availability | consul_candidates.py | measures/elect_consuls.py |
| get_consul_for_life | consul_for_life.py | effects/game_over_consul_for_life.py, effects/game_over_era_ends.py, measures/nominate_consul_for_life.py |
| get_consul_for_life_appointee | consul_for_life.py | effects/appoint_consul_for_life.py |
| get_current_description | active_motion.py | tests/s1_basic_game/s1_09_senate_phase/s1_09_0_submit_and_resolve_motion_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_623_assassination_land_bill_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_63_disband_forces_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_63_land_bill_consent_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_644_recall_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_721_successful_assassination_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_74_punishment_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_821_consul_for_life_election_test.py |
| get_defeated_measures | active_motion.py | actions/nominate_consuls.py, actions/nominate_governor.py, actions/propose_deploying_forces.py, actions/propose_disbanding_forces.py, actions/propose_minor_prosecution.py, actions/propose_recalling_forces.py, actions/propose_reinforcing_proconsul.py, actions/propose_replacing_proconsul.py, effects/auto_appoint_censor.py, effects/auto_appoint_consuls.py, effects/auto_appoint_governor.py, game_state/game_state_live.py, game_state/game_state_projection.py, game_state/game_state_snapshot.py, measures/elect_governor.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_0_submit_and_resolve_motion_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_152_tribune_veto_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_32_dictator_election_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_422_tribune_prosecution_veto_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_51_governor_consent_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_63_disband_forces_test.py |
| get_dictator_candidates_with_availability | dictator_candidates.py | measures/elect_dictator.py |
| get_disbanded_numbers | active_motion.py | game_state/game_state_live.py, game_state/game_state_projection.py, game_state/game_state_snapshot.py, measures/reject_rhodian_alliance.py, tests/s1_basic_game/s1_07_forum_phase/s1_07_21_rhodian_alliance_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_63_disband_forces_test.py |
| get_display_name_with_faction | senator_properties.py | tests/s1_basic_game/s1_07_forum_phase/s1_07_21_events_test.py |
| get_eligible_censor_candidates | censor_candidates.py | actions/nominate_censor.py, effects/auto_appoint_censor.py, measures/elect_censor.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_4_censor_test.py |
| get_eligible_consul_for_life_candidates | consul_for_life.py | actions/nominate_consul_for_life.py, measures/nominate_consul_for_life.py |
| get_eligible_consul_pairs | consul_candidates.py | actions/nominate_consuls.py, effects/auto_appoint_consuls.py, measures/elect_consuls.py |
| get_eligible_dictator_candidates | dictator_candidates.py | actions/appoint_dictator.py, actions/change_appointed_dictator.py, actions/nominate_dictator.py, measures/elect_dictator.py |
| get_eligible_master_of_horse_candidates | dictator_candidates.py | actions/select_master_of_horse.py |
| get_famine_severity | game_properties.py | actions/profiteer_from_famine.py, effects/population.py, serializers/game.py, tests/s1_basic_game/s1_10_combat_phase/s1_10_4_victory_test.py |
| get_matching_enemy_leaders | enemy_leaders.py | actions/propose_reinforcing_proconsul.py, effects/initiative_roll.py, effects/mortality.py |
| get_matching_wars | enemy_leaders.py | effects/initiative_roll.py |
| get_minimum_force_error | minimum_force.py | actions/propose_deploying_forces.py, actions/propose_replacing_proconsul.py, measures/deploy_forces.py, measures/recall_forces.py, measures/reinforce_proconsul.py, measures/replace_proconsul.py |
| get_minor_prosecution_reasons | prosecution_eligible.py | actions/propose_minor_prosecution.py, measures/minor_prosecution.py |
| get_next_faction_in_order | get_next_faction_in_order.py | actions/done.py, effects/initiative_auction_next.py, effects/initiative_next.py, effects/persuasion_counter_bribe_first.py, effects/play_cards_auto_skip.py |
| get_presiding_magistrate | senate_proposal.py | actions/close_governor_elections.py, effects/create_motion.py |
| get_province_definition | provinces.py | None |
| get_senator_codes | game_data.py | actions/call_popular_appeal.py, actions/give_speech.py, actions/play_statesman.py, effects/mortality.py, effects/special_major_prosecution_appeal.py |
| get_senator_options_with_availability | senator_options.py | measures/award_concession.py, measures/deploy_forces.py, measures/elect_governor.py, measures/major_prosecution.py, measures/minor_prosecution.py, measures/nominate_consul_for_life.py, measures/pass_land_bill.py, measures/repeal_land_bill.py, measures/replace_proconsul.py, measures/special_major_prosecution.py |
| get_suspended_motion | active_motion.py | None |
| get_votes_pending | game_properties.py | serializers/game.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_14_voting_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_821_consul_for_life_election_test.py |
| get_voting_motion | active_motion.py | actions/abstain.py, actions/accept_governorship.py, actions/accept_land_bill_sponsorship.py, actions/accept_risky_command.py, actions/advanced_vote.py, actions/call_popular_appeal.py, actions/refuse_governorship.py, actions/refuse_land_bill_sponsorship.py, actions/refuse_risky_command.py, actions/veto_with_tribune.py, actions/vote_nay.py, actions/vote_yea.py, effects/resolve_prosecution.py, effects/resolve_special_major_prosecution.py, effects/special_major_prosecution_appeal.py, pending_decisions/governorship_consent.py, pending_decisions/land_bill_sponsorship_consent.py, pending_decisions/risky_command_consent.py, tests/internals/concurrent_voting_test.py, tests/s1_basic_game/s1_07_forum_phase/s1_07_21_events_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_0_submit_and_resolve_motion_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_141_buy_votes_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_144_loss_of_influence_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_14_voting_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_152_tribune_veto_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_421_popular_appeal_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_4_censor_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_623_assassination_land_bill_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_74_punishment_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_821_consul_for_life_election_test.py |
| governor_candidates | governor_election.py | actions/close_governor_elections.py, actions/nominate_governor.py, effects/auto_appoint_governor.py, effects/auto_close_governor_elections.py, effects/governor_election_start.py, measures/elect_governor.py |
| governor_election_proposal_available | proposal_available.py | actions/nominate_governor.py, measures/elect_governor.py |
| grant_consul_for_life | consul_for_life.py | effects/appoint_consul_for_life.py |
| handle_unanimous_defeat | unanimous_defeat.py | effects/resolve_motion.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_144_loss_of_influence_test.py |
| has_active_proposal | active_motion.py | actions/abstain.py, actions/accept_prosecutor_role.py, actions/advanced_vote.py, actions/appoint_dictator.py, actions/call_popular_appeal.py, actions/cancel_tribune.py, actions/change_appointed_dictator.py, actions/change_preferred_consular_office.py, actions/close_governor_elections.py, actions/close_prosecutions.py, actions/close_senate.py, actions/refuse_prosecutor_role.py, actions/select_consular_offices.py, actions/select_preferred_consular_office.py, actions/skip_dictator_election.py, actions/submit_motion.py, actions/veto_with_tribune.py, actions/vote_call_faction.py, actions/vote_nay.py, actions/vote_yea.py, effects/auto_appoint_censor.py, effects/auto_appoint_consuls.py, effects/auto_appoint_governor.py, effects/auto_close_governor_elections.py, effects/auto_close_prosecutions.py, effects/dictator_appointment_resolve.py, effects/governor_election_start.py, effects/resolve_special_major_prosecution.py, effects/special_major_prosecution_appeal.py, engine.py, pending_decisions/assign_consular_offices.py, pending_decisions/call_faction_to_vote.py, pending_decisions/cast_vote.py, pending_decisions/close_governor_elections.py, pending_decisions/close_prosecutions.py, pending_decisions/close_senate.py, pending_decisions/initiate_dictator_election.py, pending_decisions/select_consular_office.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_0_submit_and_resolve_motion_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_11_senate_attendance_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_14_voting_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_151_tribune_proposal_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_152_tribune_veto_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_32_dictator_election_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_421_popular_appeal_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_422_tribune_prosecution_veto_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_51_governor_consent_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_5_governor_election_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_623_assassination_land_bill_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_63_land_bill_consent_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_644_recall_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_721_successful_assassination_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_74_punishment_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_821_consul_for_life_election_test.py |
| has_defeated_measure | active_motion.py | actions/nominate_consuls.py, actions/nominate_governor.py, actions/propose_deploying_forces.py, actions/propose_disbanding_forces.py, actions/propose_recalling_forces.py, actions/propose_reinforcing_proconsul.py, actions/propose_replacing_proconsul.py, game_state/game_state_projection.py, measures/award_concession.py, measures/disband_forces.py, measures/elect_consuls.py, measures/major_prosecution.py, measures/pass_land_bill.py, measures/raise_forces.py, measures/repeal_land_bill.py, measures/special_major_prosecution.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_0_submit_and_resolve_motion_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_63_disband_forces_test.py |
| has_major_prosecution_target | prosecution_eligible.py | effects/auto_close_prosecutions.py, measures/major_prosecution.py, measures/special_major_prosecution.py |
| has_minor_prosecution_target | prosecution_eligible.py | actions/propose_minor_prosecution.py, effects/auto_close_prosecutions.py, measures/minor_prosecution.py |
| has_pm_submittable_motion | active_motion.py | actions/abstain.py, actions/advanced_vote.py, actions/vote_call_faction.py, actions/vote_nay.py, actions/vote_yea.py |
| has_unavailable_proposal | active_motion.py | actions/propose_passing_land_bill.py, measures/award_concession.py, measures/pass_land_bill.py, measures/repeal_land_bill.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_621_land_bill_repeal_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_62_land_bill_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_721_successful_assassination_test.py |
| highest_ranking_senator | hrao.py | None |
| holds_major_office | governor_election.py | measures/elect_governor.py |
| implicate_faction_members | special_major_prosecution.py | effects/special_major_prosecution_appeal.py |
| insufficient_fleet_support | minimum_force.py | measures/meta/measure_available_reasons.py |
| is_consul_for_life_proposed | active_motion.py | effects/senate_phase_end.py, game_state/game_state_live.py, game_state/game_state_projection.py, game_state/game_state_snapshot.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_821_consul_for_life_election_test.py |
| is_defeated_governor_pairing | governor_election.py | actions/nominate_governor.py, measures/elect_governor.py |
| is_defeated_motion_duplicate | active_motion.py | engine.py |
| is_land_bill_assassination | assassination_participants.py | effects/resolve_assassination.py |
| is_land_victory | campaign_properties.py | actions/propose_recalling_forces.py, actions/propose_reinforcing_proconsul.py, actions/propose_replacing_proconsul.py, effects/combat_phase_end.py, effects/game_over_consul_for_life.py, effects/lay_down_command.py, effects/revolt_declaration_next.py, effects/revolution_phase_end.py, measures/recall_forces.py, measures/reinforce_proconsul.py, measures/replace_proconsul.py, serializers/campaign.py, tests/s1_basic_game/s1_10_combat_phase/s1_10_4_victory_test.py, tests/s1_basic_game/s1_11_revolution_phase/s1_11_37_revolt_battle_test.py |
| is_military_crisis | game_properties.py | serializers/game.py |
| is_rebel_army | campaign_properties.py | actions/propose_recalling_forces.py, actions/propose_reinforcing_proconsul.py, actions/propose_replacing_proconsul.py, effects/combat_phase_end.py, measures/recall_forces.py, measures/reinforce_proconsul.py, measures/replace_proconsul.py |
| is_sole_candidate | governor_election.py | effects/auto_appoint_governor.py, measures/elect_governor.py |
| kill_senator | kill_senator.py | actions/call_popular_appeal.py, actions/give_speech.py, effects/mortality.py, effects/resolve_assassination.py, effects/resolve_prosecution.py, effects/special_major_prosecution_appeal.py, tests/s1_basic_game/s1_05_mortality_phase/s1_05_31_statesman_card_death_test.py, tests/s1_basic_game/s1_05_mortality_phase/s1_05_3_death_consequences_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_31_dictator_appointment_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_5_governor_election_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_81_repopulating_rome_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_821_consul_for_life_election_test.py, tests/s1_basic_game/s1_11_revolution_phase/s1_11_372_revolt_fails_test.py |
| kill_senators | kill_senator.py | actions/call_popular_appeal.py, actions/give_speech.py, effects/mortality.py |
| land_bill_proposal_available | proposal_available.py | actions/propose_passing_land_bill.py, measures/pass_land_bill.py |
| land_bill_repeal_proposal_available | proposal_available.py | measures/repeal_land_bill.py |
| land_victors_in_declaration_order | revolt.py | effects/revolt_declaration_next.py |
| lay_down_command | lay_down_command.py | actions/lay_down_command.py, effects/lay_down_command.py, tests/s1_basic_game/s1_11_revolution_phase/s1_11_3_lay_down_command_test.py |
| leave_campaigns | kill_senator.py | None |
| legions_to_sway | revolt.py | actions/sway_the_legions.py |
| list_presets | preset_loader.py | tests/internals/preset_loading_test.py, views/dev_preset.py |
| load_enemy_leaders | game_data.py | effects/initiative_roll.py, tests/s1_basic_game/s1_07_forum_phase/s1_07_21_events_test.py, views/start_game.py |
| load_events | game_data.py | effects/initiative_roll.py |
| load_land_bills | game_data.py | actions/advanced_vote.py, measures/pass_land_bill.py, measures/repeal_land_bill.py |
| load_preset | preset_loader.py | tests/internals/preset_loading_test.py, views/dev_preset.py |
| load_provinces | game_data.py | tests/internals/province_data_test.py |
| load_senators | game_data.py | actions/play_statesman.py, effects/initiative_roll.py, views/start_game.py |
| load_statesmen | game_data.py | actions/play_statesman.py, actions/trade_card.py, effects/senate_phase_start.py, views/start_game.py |
| load_wars | game_data.py | actions/resolve_new_alliance.py, effects/new_alliance.py |
| log_no_heir | special_major_prosecution.py | effects/special_major_prosecution_appeal.py |
| log_proposal | senate_proposal.py | actions/nominate_censor.py, actions/nominate_consul_for_life.py, actions/nominate_consuls.py, actions/nominate_dictator.py, actions/nominate_governor.py, actions/propose_awarding_concession.py, actions/propose_deploying_forces.py, actions/propose_disbanding_forces.py, actions/propose_passing_land_bill.py, actions/propose_recalling_forces.py, actions/propose_reinforcing_proconsul.py, actions/propose_rejecting_rhodian_alliance.py, actions/propose_replacing_proconsul.py, engine.py |
| log_prosecution_cancelled | special_major_prosecution.py | effects/cancel_special_major_prosecution.py |
| march_on_rome | declare_revolt.py | effects/revolution_phase_end.py |
| needs_election_vote | governor_election.py | None |
| nominatable_provinces | governor_election.py | actions/nominate_governor.py, effects/auto_close_governor_elections.py, measures/elect_governor.py |
| open_governorships | governor_election.py | actions/close_governor_elections.py, effects/governor_election_start.py |
| pay_rebel_maintenance | rebel_maintenance.py | effects/revenue.py |
| persuasion_modifier | persuasion_modifier.py | actions/attempt_persuasion.py, actions/continue_persuasion.py, actions/counter_bribe.py, effects/persuasion_auto_skip.py |
| persuasion_success_chance | persuasion_success_chance.py | actions/attempt_persuasion.py, actions/continue_persuasion.py, actions/counter_bribe.py, effects/persuasion_auto_skip.py |
| pluralize | text.py | actions/advanced_vote.py, actions/call_popular_appeal.py, actions/pressure_knight.py, actions/propose_minor_prosecution.py, actions/propose_recalling_forces.py, actions/release_rebel_legions.py, actions/resolve_storm_at_sea.py, effects/revenue.py, effects/revolution_phase_end.py, effects/special_major_prosecution_appeal.py, measures/raise_forces.py, measures/special_major_prosecution.py |
| popular_appeal_outcome | popular_appeal.py | actions/call_popular_appeal.py, effects/special_major_prosecution_appeal.py |
| possessive | text.py | actions/propose_minor_prosecution.py, effects/game_over_rebel.py, effects/putting_rome_in_order.py, effects/repopulate_rome.py, measures/special_major_prosecution.py |
| province_static_fields | provinces.py | tests/internals/game_state_provinces_test.py, tests/s1_basic_game/s1_06_revenue_phase/s1_06_6_returning_governors_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_51_governor_consent_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_52_governor_recall_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_5_governor_election_test.py |
| provinces_created_by | provinces.py | None |
| punish_caught_assassin | special_major_prosecution.py | effects/resolve_assassination.py |
| raising_forces_proposal_available | proposal_available.py | measures/raise_forces.py |
| rank_key | hrao.py | None |
| rebel_unopposed | revolt.py | effects/combat_phase_end.py, effects/game_over_military_overwhelmed.py, effects/game_over_rebel.py |
| recallable_provinces | governor_election.py | None |
| recalling_forces_proposal_available | proposal_available.py | actions/propose_recalling_forces.py, measures/recall_forces.py |
| recompute_hrao | hrao.py | measures/elect_dictator.py, measures/elect_governor.py |
| record_suspended_deaths | suspended_proposal.py | None |
| reinforcing_proconsul_proposal_available | proposal_available.py | actions/propose_reinforcing_proconsul.py, measures/reinforce_proconsul.py |
| remaining_candidates | governor_election.py | actions/nominate_governor.py, effects/auto_appoint_governor.py, measures/elect_governor.py |
| replacing_proconsul_proposal_available | proposal_available.py | actions/propose_replacing_proconsul.py, measures/replace_proconsul.py |
| requires_consent | governor_election.py | actions/nominate_governor.py, measures/elect_governor.py |
| requires_force_consent | minimum_force.py | actions/propose_deploying_forces.py, actions/propose_recalling_forces.py, actions/propose_replacing_proconsul.py, measures/deploy_forces.py, measures/recall_forces.py, measures/reinforce_proconsul.py, measures/replace_proconsul.py |
| resolve_enemy_leader_dies | enemy_leader_dies.py | actions/select_enemy_leader_to_die.py, effects/putting_rome_in_order.py |
| resolve_persuasion | resolve_persuasion.py | actions/attempt_persuasion.py, actions/continue_persuasion.py, effects/persuasion_decision_auto_resolve.py |
| resolve_preset | preset_loader.py | tests/internals/preset_loading_test.py, views/dev_preset.py |
| resume_interrupted_sub_phase | resume_interrupted_sub_phase.py | effects/resolve_assassination.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_31_dictator_appointment_test.py |
| resume_proposal | suspended_proposal.py | None |
| return_governor | elect_governor.py | effects/redistribution_done.py |
| revolt_available | revolt.py | actions/declare_revolt.py, actions/sway_the_legions.py, pending_decisions/decide_whether_to_revolt.py, pending_decisions/lay_down_command.py |
| rhodian_alliance_rejection_proposal_available | proposal_available.py | actions/propose_rejecting_rhodian_alliance.py, measures/reject_rhodian_alliance.py |
| senate_open_for_proposals | senate_proposal.py | actions/nominate_censor.py, actions/nominate_consul_for_life.py, actions/nominate_consuls.py, actions/nominate_dictator.py, actions/nominate_governor.py, actions/propose_awarding_concession.py, actions/propose_deploying_forces.py, actions/propose_disbanding_forces.py, actions/propose_minor_prosecution.py, actions/propose_passing_land_bill.py, actions/propose_recalling_forces.py, actions/propose_reinforcing_proconsul.py, actions/propose_rejecting_rhodian_alliance.py, actions/propose_replacing_proconsul.py |
| senator_option | senator_options.py | actions/appoint_dictator.py, actions/attract_knight.py, actions/change_appointed_dictator.py, actions/contribute.py, actions/faction_leader_change.py, actions/faction_leader_select.py, actions/initiative_auction_pay.py, actions/nominate_censor.py, actions/nominate_consul_for_life.py, actions/nominate_consuls.py, actions/nominate_dictator.py, actions/nominate_governor.py, actions/pay_ransom.py, actions/play_concession.py, actions/propose_awarding_concession.py, actions/propose_deploying_forces.py, actions/propose_minor_prosecution.py, actions/propose_passing_land_bill.py, actions/propose_replacing_proconsul.py, actions/select_master_of_horse.py, actions/select_preferred_attacker.py, actions/select_senator.py, actions/sponsor_games.py, actions/transfer_talents.py |
| senators_awaiting_promotion | repopulation.py | effects/repopulate_rome.py |
| send_resolver_state | resolver_cache.py | views/dev_resolver.py |
| set_hrao | hrao.py | actions/lay_down_command.py, actions/pay_ransom.py, effects/combat_phase_end.py, effects/lay_down_command.py, effects/redistribution_done.py, tests/s1_basic_game/s1_05_mortality_phase/s1_05_2_mortality_phase_draw_test.py, tests/s1_basic_game/s1_07_forum_phase/s1_07_21_events_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_11_hrao_test.py |
| shuffle_card_into_top | deck.py | tests/internals/deck_test.py |
| special_major_prosecution_proposal | special_major_prosecution.py | tests/s1_basic_game/s1_09_senate_phase/s1_09_74_punishment_test.py |
| statesman_in_play | statesman.py | effects/initiative_roll.py, effects/putting_rome_in_order.py |
| step_down_by_choice | unanimous_defeat.py | actions/step_down_as_presiding_magistrate.py |
| string_to_unit_list | unit_lists.py | None |
| string_to_unit_lists | unit_lists.py | None |
| suspend_proposal | suspended_proposal.py | tests/s1_basic_game/s1_09_senate_phase/s1_09_623_assassination_land_bill_test.py |
| suspended_deaths | suspended_proposal.py | None |
| to_family_adjective | text.py | effects/initiative_roll.py |
| to_sentence_case | text.py | actions/resolve_storm_at_sea.py, effects/senate_phase_end.py |
| transfer_power_consuls | transfer_power_consuls.py | actions/select_consular_offices.py, effects/preferred_consular_offices.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_31_dictator_appointment_test.py, tests/s1_basic_game/s1_09_senate_phase/s1_09_33_master_of_horse_test.py, tests/s1_basic_game/s1_10_combat_phase/s1_10_8_dictator_proconsul_test.py |
| transfer_presiding_magistrate_to_hrao | transfer_presiding_magistrate.py | None |
| unaligned_senators_in_rome | repopulation.py | actions/select_senator.py, effects/repopulate_rome.py |
| unit_list_to_string | unit_lists.py | actions/disband_released_legions.py, actions/propose_deploying_forces.py, actions/propose_disbanding_forces.py, actions/propose_recalling_forces.py, actions/propose_reinforcing_proconsul.py, actions/release_rebel_legions.py, actions/sway_the_legions.py, measures/deploy_forces.py, measures/disband_forces.py, measures/raise_forces.py, measures/recall_forces.py, measures/reinforce_proconsul.py, measures/reject_rhodian_alliance.py |
| vacant_provinces | governor_election.py | effects/auto_appoint_governor.py, measures/elect_governor.py |
| websocket_timestamp | timestamps.py | consumers/game.py, consumers/player.py, game_state/send_game_state.py |
