#ifndef SCREEN_H
#define SCREEN_H
#include "types.h"
#include "system.h"
#include "string.h"
                                                   //We define the screen width, height, and depth.
void clearLine(uint8 from,uint8 to);
void updateCursor();
void clearScreen();

void scrollUp(uint8 lineNumber);


void newLineCheck();

void printch(char c);

void print(string ch);


#endif