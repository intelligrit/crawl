/**
 * @file
 * @brief Onward: a normal game where death can be paid off with score.
 *
 * Added by Intelligrit for Dungeon Crawl 508.
**/

#include "AppHdr.h"

#include "onward.h"

#include "env.h"
#include "hiscores.h"
#include "macro.h"
#include "message.h"
#include "notes.h"
#include "player.h"
#include "prompt.h"
#include "state.h"
#include "stringutil.h"
#include "terrain.h"

// Saved with the character, so they survive the checkpoint made at death.
#define ONWARD_CONTINUES_KEY "onward_continues"
#define ONWARD_POINTS_SPENT_KEY "onward_points_spent"
#define ONWARD_REVIVAL_KEY "onward_revival"

bool game_is_onward()
{
    return crawl_state.type == GAME_TYPE_ONWARD;
}

static int _saved(const char *key)
{
    return you.props.exists(key) ? you.props[key].get_int() : 0;
}

int onward_continues()
{
    return _saved(ONWARD_CONTINUES_KEY);
}

int onward_points_spent()
{
    return _saved(ONWARD_POINTS_SPENT_KEY);
}

// Round the remaining score down, even for odd scores.
int onward_continue_cost(int points)
{
    return points - points / 2;
}

// At least one point must be spent and one kept.
bool onward_can_afford_continue(int points)
{
    return points >= 2;
}

void onward_pay(int cost)
{
    you.props[ONWARD_CONTINUES_KEY].get_int()++;
    you.props[ONWARD_POINTS_SPENT_KEY].get_int() += cost;
    you.props[ONWARD_REVIVAL_KEY] = true;
}

// Called for each real death. Paying buys one extra life, which player_die()
// then spends exactly as it does a Felid's.
void onward_offer_continue(const scorefile_entry &se)
{
    // Free lives go first. With no max HP, revive() would immediately kill
    // the player again.
    if (!game_is_onward() || you.lives || you.hp_max <= 0)
        return;

    mprf(MSGCH_WARN, "You have fallen.");
    flush_input_buffer(FLUSH_FORCE_MORE);

    if (!onward_can_afford_continue(se.get_score()))
    {
        mprf(MSGCH_WARN, "You need at least 2 points to continue.");
        return;
    }

    const int cost = onward_continue_cost(se.get_score());
    const string points = make_stringf("%d point%s", cost, cost == 1 ? "" : "s");
    const string prompt = "Continue in the dungeon at the cost of half your "
                          "points (" + points + ")?";
    // Keep the character alive if the connection dropped during the prompt.
    if (!yesno(prompt.c_str(), false, 0) && !crawl_state.seen_hups)
        return;

    take_note(Note(NOTE_MESSAGE, 0, 0,
                   "Continued onward at the cost of " + points + "."));
    onward_pay(cost);
    you.lives++;
}

// Whether a revived player stays where they fell. Not if the floor itself
// would just kill them again.
bool onward_stays_put()
{
    const bool paid = you.props.exists(ONWARD_REVIVAL_KEY);
    you.props.erase(ONWARD_REVIVAL_KEY);
    return paid && !is_feat_dangerous(env.grid(you.pos()), true);
}

// Scores are recomputed from scratch. Only deduct points already spent, so
// that future earnings and the win bonus retain full value.
int onward_adjust_score(int &points)
{
    if (!game_is_onward())
        return 0;
    points = max(0, points - onward_points_spent());
    return onward_continues();
}

// Onward games always carry the field, so a clean win is visibly onward=0
// rather than indistinguishable from a normal game's entry.
void onward_add_field(xlog_fields &fields, int continues)
{
    if (game_is_onward() || continues)
        fields.add_field("onward", "%d", continues);
}

// Add the number of deaths after the score that starts a description.
string onward_describe(const string &desc, int continues, int death_type)
{
    if (!game_is_onward() && !continues)
        return desc;
    // Continues are the deaths that were paid for; a game that ended in
    // death has one more.
    const bool died = death_type != KILLED_BY_WINNING
                      && death_type != KILLED_BY_QUITTING
                      && death_type != KILLED_BY_LEAVING;
    const int deaths = continues + (died ? 1 : 0);
    const size_t end = desc.find(' ', desc.find_first_not_of(' '));
    return desc.substr(0, end)
           + make_stringf(" (%d death%s)", deaths, deaths == 1 ? "" : "s")
           + desc.substr(end);
}
