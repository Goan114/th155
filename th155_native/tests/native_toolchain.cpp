#if !defined(_M_IX86) || _MSC_FULL_VER != 190024210
#error The native target requires the x86 compiler from VS 2015 Update 3, build 24210.
#endif

extern "C" int __cdecl start()
{
    // This gate checks the compiler/architecture and PE linker fingerprints.
    // It must not depend on the retired archive reconstruction source tree.
    return 0;
}
