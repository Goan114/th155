Microsoft (R) COFF/PE Dumper Version 14.00.24210.0
Copyright (C) Microsoft Corporation.  All rights reserved.


Dump of file D:\Touhou-project\Game\th155-1.21b\th155.exe

File Type: EXECUTABLE IMAGE

  0040E6E0: 55                 push        ebp
  0040E6E1: 8B EC              mov         ebp,esp
  0040E6E3: 8A 4D 10           mov         cl,byte ptr [ebp+10h]
  0040E6E6: 33 C0              xor         eax,eax
  0040E6E8: 83 3D 7C AE 8D 00  cmp         dword ptr ds:[008DAE7Ch],1
            01
  0040E6EF: 0F B6 D1           movzx       edx,cl
  0040E6F2: 0F 94 C0           sete        al
  0040E6F5: 3B C2              cmp         eax,edx
  0040E6F7: 75 1A              jne         0040E713
  0040E6F9: 33 C0              xor         eax,eax
  0040E6FB: 84 C9              test        cl,cl
  0040E6FD: 6A 00              push        0
  0040E6FF: 0F 94 C0           sete        al
  0040E702: A3 7C AE 8D 00     mov         dword ptr ds:[008DAE7Ch],eax
  0040E707: A1 A0 AE 8D 00     mov         eax,dword ptr ds:[008DAEA0h]
  0040E70C: 52                 push        edx
  0040E70D: 50                 push        eax
  0040E70E: 8B 08              mov         ecx,dword ptr [eax]
  0040E710: FF 51 28           call        dword ptr [ecx+28h]
  0040E713: 8A 45 14           mov         al,byte ptr [ebp+14h]
  0040E716: A2 01 AF 89 00     mov         byte ptr ds:[0089AF01h],al
  0040E71B: A2 2D AD 8D 00     mov         byte ptr ds:[008DAD2Dh],al
  0040E720: 5D                 pop         ebp
  0040E721: C3                 ret
  0040E722: CC                 int         3

  Summary

      387000 .text
