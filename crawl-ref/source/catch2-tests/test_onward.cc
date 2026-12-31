#include "catch_amalgamated.hpp"

#include "AppHdr.h"
#include "dungeon.h"
#include "env.h"
#include "game-type.h"
#include "hiscores.h"
#include "initfile.h"
#include "kill-method-type.h"
#include "onward.h"
#include "player.h"
#include "state.h"
#include "unwind.h"

#include "test_player_fixture.h"

// Every game-type switch in the codebase has a `default:` label, so a new
// mode that is missing from one compiles fine and silently behaves like a
// normal game (shared save directory, shared scorefile). These pin each one.
TEST_CASE("Onward mode is a distinct game type everywhere", "[single-file]")
{
    unwind_var<game_type> gt(crawl_state.type, GAME_TYPE_ONWARD);

    REQUIRE(game_is_onward());
    REQUIRE_FALSE(crawl_state.game_is_normal());
    REQUIRE_FALSE(crawl_state.game_is_sprint());
    REQUIRE_FALSE(crawl_state.game_is_descent());

    // Behaves like a normal dungeon game apart from death.
    REQUIRE(crawl_state.game_has_random_floors());
    REQUIRE(crawl_state.game_saves_prefs());

    // Never shares files with real games.
    REQUIRE(gametype_to_str(GAME_TYPE_ONWARD) == "onward");
    REQUIRE(crawl_state.game_type_name() == "Onward");
    REQUIRE(crawl_state.game_savedir_path() == "onward/");
    REQUIRE(crawl_state.game_type_qualifier() == "-onward");
}

TEST_CASE("Onward continue is refused when the score cannot pay",
          "[single-file]")
{
    // Need at least 2 points: half rounds down to >= 1 spent and >= 1 kept.
    REQUIRE_FALSE(onward_can_afford_continue(0));
    REQUIRE_FALSE(onward_can_afford_continue(1));
    REQUIRE(onward_can_afford_continue(2));
    // Cost rounds up (remainder rounds down): 3 -> keep 1, spend 2.
    REQUIRE(onward_continue_cost(2) == 1);
    REQUIRE(onward_continue_cost(3) == 2);
    REQUIRE(onward_can_afford_continue(3));
}

TEST_CASE_METHOD(MockPlayerYouTestsFixture,
                 "Onward continues are counted on the player", "[single-file]")
{
    REQUIRE(onward_continues() == 0);
    onward_pay(onward_continue_cost(100));
    onward_pay(onward_continue_cost(50));
    REQUIRE(onward_points_spent() == 75);
    REQUIRE(onward_continues() == 2);
}

TEST_CASE_METHOD(MockPlayerYouTestsFixture,
                 "Onward applies the penalty to the recorded score", "[single-file]")
{
    unwind_var<game_type> gt(crawl_state.type, GAME_TYPE_ONWARD);
    // The player fixture has no dungeon or vaults.
    unwind_var<unsigned int> vault(env.level_map_ids(you.pos()), INVALID_MAP_INDEX);
    you.experience = 10; // 7 points
    const scorefile_entry before(0, MID_NOBODY, KILLED_BY_SOMETHING, nullptr);
    REQUIRE(before.get_score() == 7);
    REQUIRE(before.raw_string().find(":onward=0") != string::npos);

    onward_pay(onward_continue_cost(before.get_score()));
    const scorefile_entry after(0, MID_NOBODY, KILLED_BY_QUITTING, nullptr);
    REQUIRE(after.get_score() == 3);
    REQUIRE(after.raw_string().find(":onward=1") != string::npos);
    REQUIRE(hiscores_format_single(after).find("3 (1 death) ") != string::npos);

    you.experience = 20; // Earn another 7 points at full value.
    const scorefile_entry later(0, MID_NOBODY, KILLED_BY_SOMETHING, nullptr);
    REQUIRE(later.get_score() == 10);
    onward_pay(onward_continue_cost(later.get_score()));
    const scorefile_entry again(0, MID_NOBODY, KILLED_BY_LEAVING, nullptr);
    REQUIRE(again.get_score() == 5);
    REQUIRE(hiscores_format_single(again).find("5 (2 deaths) ") != string::npos);

    crawl_state.type = GAME_TYPE_NORMAL;
    const scorefile_entry normal(0, MID_NOBODY, KILLED_BY_SOMETHING, nullptr);
    REQUIRE(normal.get_score() == 14);
    REQUIRE(normal.raw_string().find(":onward=") == string::npos);
    REQUIRE(hiscores_format_single(normal).find("death") == string::npos);
}

TEST_CASE("Onward continues survive an xlog round trip and are described",
          "[single-file]")
{
    unwind_var<game_type> gt(crawl_state.type, GAME_TYPE_ONWARD);

    scorefile_entry se;
    REQUIRE(se.parse("v=0.34.1:lv=0.1:name=Test:race=Minotaur:cls=Fighter"
                     ":xl=5:sc=250:ktyp=mon:killer=an ogre:onward=2"
                     ":start=20260830000000S:end=20260830000100S"));
    REQUIRE(se.raw_string().find(":onward=2") != string::npos);
    // Two paid continues plus the death that ended the game.
    REQUIRE(hiscores_format_single_long(se, true).find("250 (3 deaths) Test")
            != string::npos);
    REQUIRE(hiscores_format_single(se).find("250 (3 deaths) Test")
            != string::npos);

    scorefile_entry win;
    REQUIRE(win.parse("v=0.34.1:lv=0.1:name=Win:race=Minotaur:cls=Fighter"
                      ":xl=27:sc=900000:ktyp=winning:onward=1"
                      ":start=20260830000000S:end=20260830000100S"));
    REQUIRE(hiscores_format_single(win).find("900000 (1 death) Win")
            != string::npos);

    scorefile_entry clean;
    REQUIRE(clean.parse("v=0.34.1:lv=0.1:name=Clean:race=Minotaur:cls=Fighter"
                        ":xl=27:sc=900000:ktyp=winning"
                        ":start=20260830000000S:end=20260830000100S"));
    REQUIRE(hiscores_format_single(clean).find("900000 (0 deaths) Clean")
            != string::npos);
}

TEST_CASE_METHOD(MockPlayerYouTestsFixture,
                 "Only a paid continue leaves the player where they fell",
                 "[single-file]")
{
    REQUIRE_FALSE(onward_stays_put());
    onward_pay(1);
    REQUIRE(onward_stays_put());
    REQUIRE_FALSE(onward_stays_put()); // Used up.
}

TEST_CASE_METHOD(MockPlayerYouTestsFixture,
                 "Paid continues use up no future Felid lives",
                 "[single-file]")
{
    you.lives = 0;
    you.deaths = 0;
    const bool before = will_gain_life(6);
    onward_pay(1);
    you.deaths++;
    REQUIRE(will_gain_life(6) == before);
}
