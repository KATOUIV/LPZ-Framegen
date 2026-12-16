"""LPZ boot3 - CAMPO DE VISAO ABERTO (overscan, warp22). O jogo desenha com a camera um pouco mais aberta (k x a tangente da
metade do campo de visao) e o XRS Instant (zoom = k - 1) recorta o centro: o enquadramento volta ao normal e a faixa que
entra pela borda no giro passa a ser cenario de verdade, desenhado pelo jogo, em vez de inventado.
(v2) +0x44 = mascara dos 4 pontos (1 c1, 2 c2, 4 r1, 8 p1; chave fovmask) para achar o que derruba o jogo.
k (float) fica em CAVE_STATE + 0x40 (bss, 0 no inicio = desligado); o injetor (mihawk) escreve ao vivo pela chave "fov"
do /data/lpz/tune.txt (porcentagem: 106 = 6% mais aberto). So mexe na perspectiva 16:9 (+-2%) e em campos < 160 graus.
Quatro pontos do jogo (RVA, eboot em 0x400000): o FOV da camera neste quadro e no anterior (os vetores de movimento
seguem coerentes), o FOV do quadro de render, e a montagem da perspectiva. Codigo proprio do LPZ, escrito do zero.
Gera fov.h (codigo + ganchos com os bytes originais conferidos no eboot de analysis/).
(v1.4.0) RELOCAVEL: a rotina vive no fim do .eh_frame (shared/ehcave.h, EH_FOV_OFF), fora das cavernas do VI-Patch; k e a
mascara ficam DENTRO dela (rip-relativo, FOV_K_OFF/FOV_M_OFF). O boot3 corrige os saltos de volta (FOV_REL) e monta os ganchos."""
import os, subprocess, tempfile, struct
B = 0x400000
ORG = 0x10000000   # (v1.4.0) so para montar; o boot3 reloca para o .eh_frame
ORG_ANTIGO = B + 0x8f692e0                    # (warp26) comeco da faixa vazia 0x8f692dc..0x8f69800 (conferida vazia no eboot); antes 0x8f69800. Zona livre do fim do codigo do jogo (antiga area do LPZ; conferida vazia antes de escrever)
ASPECT = B + 0xE7BBB18                 # proporcao da tela (float) que a camera usa
DBGF = B + 0xD826A14                   # byte de flags lido pela instrucao original do ponto R1
f2i = lambda x: struct.unpack('<I', struct.pack('<f', x))[0]
HOOKS = [  # (nome, rva, bytes originais, volta)
    ('c1', 0xa7a35b, 'c5fa1085d0f1ffff', 0xa7a363),   # vmovss xmm0, [rbp-0xe30]   FOV da camera (quadro atual)
    ('c2', 0xa7a44c, 'c5fb1085d0f1ffff', 0xa7a454),   # vmovsd xmm0, [rbp-0xe30]   {FOV, perto} (quadro anterior)
    ('r1', 0xa78625, 'f605e8e3da0c04',   0xa7862c),   # test byte [DBGF], 4        FOV do quadro de render
    ('p1', 0x196c03c, 'c5fa118bdc060000', 0x196c044), # vmovss [rbx+0x6dc], xmm1   montagem da perspectiva (xmm0 FOV, xmm1 proporcao)
]
src = f"""
.intel_syntax noprefix
.set ASPECT, {ASPECT:#x}
.set DBGF, {DBGF:#x}
.set RET_C1, {B + HOOKS[0][3]:#x}
.set RET_C2, {B + HOOKS[1][3]:#x}
.set RET_R1, {B + HOOKS[2][3]:#x}
.set RET_P1, {B + HOOKS[3][3]:#x}
.globl _start
_start:
c1:     test byte ptr [rip + mdata], 1
        jnz 1f
        vmovss xmm0, dword ptr [rbp - 0xe30]
        .byte 0xe9
        .long RET_C1 - . - 4
1:      call lerfov
        .byte 0xe9
        .long RET_C1 - . - 4
c2:     test byte ptr [rip + mdata], 2
        jnz 1f
        vmovsd xmm0, qword ptr [rbp - 0xe30]
        .byte 0xe9
        .long RET_C2 - . - 4
1:      call lerfov
        vpinsrd xmm0, xmm0, dword ptr [rbp - 0xe2c], 1
        .byte 0xe9
        .long RET_C2 - . - 4
r1:     test byte ptr [rip + mdata], 4
        jz 2f
        push rax
        push rcx
        push rdx
        imul rdx, r12, 0xb0
        add rdx, rbx
        mov ecx, dword ptr [ASPECT]
        mov eax, dword ptr [rdx + 0x1d10]
        call abre
        mov dword ptr [rdx + 0x1d10], eax
        pop rdx
        pop rcx
        pop rax
2:      test byte ptr [DBGF], 4
        .byte 0xe9
        .long RET_R1 - . - 4
p1:     test byte ptr [rip + mdata], 8
        jz 3f
        push rax
        push rcx
        vmovd ecx, xmm1
        vmovd eax, xmm0
        call abre
        vmovd xmm0, eax
        pop rcx
        pop rax
3:      vmovss dword ptr [rbx + 0x6dc], xmm1
        .byte 0xe9
        .long RET_P1 - . - 4
lerfov: push rax
        push rcx
        mov ecx, dword ptr [ASPECT]
        mov eax, dword ptr [rbp - 0xe30]
        call abre
        vmovd xmm0, eax
        pop rcx
        pop rax
        ret
# abre: eax = FOV (graus, float), ecx = proporcao (float) -> eax = 2 atan(k tan(FOV/2)). So muda flags.
abre:   cmp ecx, {f2i(16 / 9 * 0.98):#x}
        jb 9f
        cmp ecx, {f2i(16 / 9 * 1.02):#x}
        ja 9f
        cmp eax, {f2i(1.0):#x}
        jb 9f
        cmp eax, {f2i(160.0):#x}
        jae 9f
        push rdx
        mov edx, dword ptr [rip + kdata]
        cmp edx, {f2i(0.5):#x}
        jbe 8f
        cmp edx, {f2i(2.0):#x}
        jae 8f
        cmp edx, {f2i(1.0):#x}
        je 8f
        sub rsp, 16
        mov dword ptr [rsp], eax
        mov dword ptr [rsp + 4], edx
        test byte ptr [rip + mdata], 16                 # (v3) 16 = conta linear (FOV x k) sem x87, so SSE em xmm7 salvo
        jz 7f
        sub rsp, 16
        vmovdqu xmmword ptr [rsp], xmm7
        vmovss xmm7, dword ptr [rsp + 16]
        vmulss xmm7, xmm7, dword ptr [rsp + 20]
        vmovd eax, xmm7
        vmovdqu xmm7, xmmword ptr [rsp]
        add rsp, 32
        jmp 8f
7:      fld dword ptr [rsp]
        fmul dword ptr [rip + meio]
        fptan
        fstp st(0)
        fmul dword ptr [rsp + 4]
        fld1
        fpatan
        fmul dword ptr [rip + dobro]
        fstp dword ptr [rsp]
        mov eax, dword ptr [rsp]
        add rsp, 16
8:      pop rdx
9:      ret
meio:   .long {f2i(3.141592653589793 / 360.0):#x}
dobro:  .long {f2i(360.0 / 3.141592653589793):#x}
kdata:  .long 0
mdata:  .long 0
"""
llvm = r'C:/Program Files/LLVM/bin/'
tmp = tempfile.mkdtemp()
s, o, e, b, m = (os.path.join(tmp, x) for x in ('f.s', 'f.o', 'f.elf', 'f.bin', 'f.map'))
open(s, 'w').write(src)
subprocess.check_call([llvm + 'clang.exe', '-target', 'x86_64-unknown-none', '-c', s, '-o', o])
subprocess.check_call([llvm + 'ld.lld.exe', '-o', e, o, '--image-base=0', '-Ttext=%#x' % ORG, '-e', '_start', '-Map', m, '--no-relax'])
subprocess.check_call([llvm + 'llvm-objcopy.exe', '-O', 'binary', '--only-section=.text', e, b])
code = open(b, 'rb').read()
syms = {}
for line in subprocess.check_output([llvm + 'llvm-nm.exe', e], text=True).splitlines():
    p = line.split()
    if len(p) == 3: syms[p[2]] = int(p[0], 16)
assert len(code) <= 0x200, len(code)                                  # EH_FOV_MAX
# saltos de volta para o jogo (rel32 para enderecos fixos): achados montando de novo 16 MiB adiante
e2, b2 = e + '2', b + '2'
subprocess.check_call([llvm + 'ld.lld.exe', '-o', e2, o, '--image-base=0', '-Ttext=%#x' % (ORG + 0x1000000), '-e', '_start', '--no-relax'])
subprocess.check_call([llvm + 'llvm-objcopy.exe', '-O', 'binary', '--only-section=.text', e2, b2])
code2 = open(b2, 'rb').read(); assert len(code2) == len(code)
rel = [i for i in range(len(code) - 3) if struct.unpack_from('<i', code, i)[0] - struct.unpack_from('<i', code2, i)[0] == 0x1000000]
assert len(rel) == 6, rel   # 6 voltas (c1 x2, c2 x2, r1, p1)
assert sum(a != b for a, b in zip(code, code2)) <= 4 * len(rel)   # nada mais depende do endereco

# conferencia com o eboot (analysis/eboot.elf): bytes originais e zona vazia
assert os.environ.get('LPZ_EBOOT'), 'set LPZ_EBOOT = your own decrypted eboot (only to regenerate fov.h, which is already in the repository)'
d = open(os.environ['LPZ_EBOOT'], 'rb').read()
def rd(rva, n):
    off = struct.unpack_from('<Q', d, 0x20)[0]
    for i in range(struct.unpack_from('<H', d, 0x38)[0]):
        t, fl, fo, va, pa, fs, ms, al = struct.unpack_from('<IIQQQQQQ', d, off + i * 56)
        if t == 1 and va <= rva < va + ms: return (d[fo + rva - va: fo + rva - va + n] + b'\0' * n)[:n] if rva - va < fs else b'\0' * n
lines = []
for nome, rva, orig, ret in HOOKS:
    ob = bytes.fromhex(orig); assert rd(rva, len(ob)) == ob, nome
    site = B + rva
    lines.append('  {%#xULL, %d, {%s}, %#x},   /* %s */' % (site, len(ob), ','.join(str(x) for x in ob), syms[nome] - ORG, nome))
with open(os.path.join(os.path.dirname(__file__), 'fov.h'), 'w', newline='\n') as f:
    f.write('/* gerado por mkfov.py: campo de visao aberto (overscan), relocavel (v1.4.0) */\n#define FOV_K_OFF %#x\n#define FOV_M_OFF %#x\n#define FOV_ORG %#xULL\n' % (syms['kdata'] - ORG, syms['mdata'] - ORG, ORG))
    f.write('static const uint16_t FOV_REL[%d] = {%s};   /* rel32 de volta ao jogo: somar (FOV_ORG - endereco real) */\n' % (len(rel), ','.join(str(x) for x in rel)))
    f.write('static const uint8_t FOV_CODE[%d] = {%s};\n' % (len(code), ','.join(str(x) for x in code)))
    f.write('struct fov_hook { uint64_t site; int n; uint8_t orig[8]; uint32_t entry; };\nstatic const struct fov_hook FOV_HOOKS[4] = {\n%s\n};\n' % '\n'.join(lines))
print(len(code), 'bytes, voltas', rel, {k: hex(v - ORG) for k, v in syms.items() if k in ('c1', 'c2', 'r1', 'p1', 'kdata', 'mdata')})
