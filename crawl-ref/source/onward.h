/**
 * @file
 * @brief Onward: a normal game where death can be paid off with score.
 *
 * Added by Intelligrit for Dungeon Crawl 508. Everything Onward does is in
 * onward.cc; other files only call it, to keep updating Crawl easy.
**/

#pragma once

#include "kill-method-type.h"

class scorefile_entry;
class xlog_fields;

bool game_is_onward();

int onward_continues();
int onward_points_spent();
int onward_continue_cost(int points);
bool onward_can_afford_continue(int points);
void onward_pay(int cost);

void onward_offer_continue(const scorefile_entry &se);
bool onward_stays_put();

int onward_adjust_score(int &points);
void onward_add_field(xlog_fields &fields, int continues);
string onward_describe(const string &desc, int continues, int death_type);
