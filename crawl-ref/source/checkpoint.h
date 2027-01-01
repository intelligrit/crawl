/**
 * @file
 * @brief Saves the game when the server asks, without closing it.
 *
 * Added by Intelligrit for Dungeon Crawl 508.
**/

#pragma once

#include "command-type.h"

void checkpoint_asked();
void checkpoint_at_prompt();
void checkpoint_before(command_type cmd);
