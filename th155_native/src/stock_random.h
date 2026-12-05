// Included when compiling the upstream Squirrel math library for either target.
#include <stdlib.h>
#include <stdint.h>
#include <math.h>
#include <squirrel.h>

static uint32_t battle_random_state = 1;

extern "C" unsigned read_battle_random_state() {return battle_random_state;}

static void stock_srand(unsigned int seed) {
    battle_random_state = seed;
}

static int stock_rand() {
    battle_random_state = battle_random_state * 214013u + 2531011u;
    return (battle_random_state >> 16) & 0x7fff;
}

// Win32 CVTTSS2SI returns 0x80000000 for NaNs and out-of-range floats.
static SQRESULT stock_math_getinteger(HSQUIRRELVM vm, SQInteger index, SQInteger* result) {
    if (sq_gettype(vm, index) != OT_FLOAT) return sq_getinteger(vm, index, result);
    SQFloat value;
    if (SQ_FAILED(sq_getfloat(vm, index, &value))) return SQ_ERROR;
    *result = value >= -2147483648.0f && value < 2147483648.0f
        ? static_cast<SQInteger>(value) : INT32_MIN;
    return SQ_OK;
}

#define sq_getinteger stock_math_getinteger
#undef RAND_MAX
#define RAND_MAX 32767
#define srand stock_srand
#ifdef TH155_TRACE_LOGIC_RNG
#include <stdio.h>
static int trace_stock_rand(HSQUIRRELVM vm) {
    const int value=stock_rand();SQStackInfos info={};
    sq_stackinfos(vm,1,&info);
    fprintf(stderr,"RNG %u %d %s:%d %s\n",battle_random_state,value,
        info.source?info.source:"?",int(info.line),info.funcname?info.funcname:"?");
    return value;
}
#define rand() trace_stock_rand(v)
#else
#define rand stock_rand
#endif

// The retail wrapper evaluates atan2 in double precision before pushing SQFloat.
// Select the double overload explicitly instead of the wasm float overload.
static double stock_atan2(double y, double x) {
    return ::atan2(y, x);
}
#define atan2 stock_atan2
