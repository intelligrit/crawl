/**
 * @file
 * @brief Saves the game when the server asks, without closing it.
 *
 * The server asks before it freezes an idle game, and now and then during
 * play. The game is only saved between commands. Behind a menu or a question an
 * action may be half done, so a request that arrives then is kept for the next
 * command. Once a server has asked, the game is also saved just before any
 * command that might open one. A server that never asks sees no change.
 *
 * Added by Intelligrit for Dungeon Crawl 508.
**/

#include "AppHdr.h"

#ifdef USE_TILE_WEB

#include "checkpoint.h"

#include "cio.h"
#include "files.h"
#include "player.h"
#include "state.h"
#include "tileweb.h"
#include "ui.h"

static bool _server_asks = false;
static bool _waiting = false;
static int _saved_turn = -1;

static void _answer(bool saved)
{
    tiles.send_message("{\"msg\":\"checkpoint\",\"saved\":%s,\"turn\":%d}",
                       saved ? "true" : "false", you.num_turns);
}

static void _save()
{
    _waiting = false;
    _saved_turn = you.num_turns;
    save_level(level_id::current());
    save_game(false);
    _answer(true);
}

static bool _can_save()
{
    return you.save && you.on_current_level && !you.turn_is_over
           && !crawl_state.seen_hups
           && !crawl_state.disables[DIS_SAVE_CHECKPOINTS];
}

// A request arrived. Crawl can be waiting for anything.
void checkpoint_asked()
{
    _server_asks = true;
    if (crawl_state.waiting_for_command && _can_save()
        && mouse_control::current_mode() == MOUSE_MODE_COMMAND
        && !ui::has_layout())
    {
        _save();
        return;
    }
    _waiting = true;
    _answer(false);
}

// Crawl is about to wait for a command.
void checkpoint_at_prompt()
{
    if (_waiting && _can_save())
        _save();
}

// Commands that fill ordinary play and do not open anything.
static bool _is_plain(command_type cmd)
{
    if (cmd == CMD_PRIMARY_ATTACK || cmd == CMD_OPEN_DOOR
        || cmd == CMD_CLOSE_DOOR)
    {
        return false; // can ask where
    }
    return cmd <= CMD_REST || cmd == CMD_WAIT || cmd == CMD_EXPLORE
           || cmd == CMD_EXPLORE_NO_REST || cmd == CMD_MOUSE_MOVE
           || cmd == CMD_AUTOFIGHT || cmd == CMD_AUTOFIGHT_NOMOVE
           || cmd == CMD_AUTOFIRE;
}

// Crawl has a command and has not started on it.
void checkpoint_before(command_type cmd)
{
    if (_server_asks && you.num_turns != _saved_turn && !_is_plain(cmd)
        && _can_save())
    {
        _save();
    }
}

#endif
