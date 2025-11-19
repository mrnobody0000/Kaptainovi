cat > kaptainovi.py <<'EOF'
#!/usr/bin/env python3
"""
KAPTANOVI SAFE v2 — FILE VAULT EDITION
Now stores ANY file you drag in
Kaiboy × Grok — November 17 2025
"""

import os, json, getpass, struct, hashlib, base64
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

VAULT = Path("vault.kap")
BACKUP_DIR = Path("backups")
BACKUP_DIR.mkdir(exist_ok=True)

def rotl(a,b): return ((a<<b)&0xffffffff)|(a>>(32-b))
def quarter(a,b,c,d):
    a=(a+b)&0xffffffff; d=rotl(d^a,16)
    c=(c+d)&0xffffffff; b=rotl(b^c,12)
    a=(a+b)&0xffffffff; d=rotl(d^a,8)
    c=(c+d)&0xffffffff; b=rotl(b^c,7)
    return a,b,c,d

def chacha20_block(key,nonce,counter=0):
    const=[0x61707865,0x3320646e,0x79622d32,0x6b206574]
    k=struct.unpack("<8I",key)
    n=struct.unpack("<3I",nonce.ljust(12,b"\0")[:12])
    state=const+list(k)+[counter]+list(n)
    x=list(state)
    for _ in range(10):
        for diag in ((0,4,8,12),(1,5,9,13),(2,6,10,14),(3,7,11,15),(0,5,10,15),(1,6,11,12),(2,7,8,13),(3,4,9,14)):
            a,b,c,d=diag; x[a],x[b],x[c],x[d]=quarter(x[a],x[b],x[c],x[d])
    return bytes((x[i]+state[i])&0xff for i in range(16))

def poly1305(key,msg):
    r=int.from_bytes(key[:16],"little")&0x0ffffffc0ffffffc0ffffffc0fffffff
    s=int.from_bytes(key[16:32],"little")
    a=0; p=(1<<130)-5
    for i in range(0,len(msg),16):
        n=int.from_bytes((msg[i:i+16]+b"\x01").ljust(17,b"\x00"),"little")
        a=((a+n)*r)%p
    return ((a+s)&((1<<128)-1)).to_bytes(16,"little")

def backup():
    if VAULT.exists():
        ts = time.strftime("%Y%m%d-%H%M%S")
        BACKUP_DIR.mkdir(exist_ok=True)
        VAULT.copy(VAULT.with_name(f"vault_{ts}.kap").replace(BACKUP_DIR))

def encrypt(key, data):
    nonce = os.urandom(12)
    poly_key = chacha20_block(key, nonce, 0)[:32]
    ct = bytes(a^b for a,b in zip(data, chacha20_block(key, nonce, 1)))
    tag = poly1305(poly_key, ct + struct.pack("<QQ", len(ct), 0))
    return nonce + ct + tag

def decrypt(key, blob):
    nonce, ct, tag = blob[:12], blob[12:-16], blob[-16:]
    poly_key = chacha20_block(key, nonce, 0)[:32]
    expected = poly1305(poly_key, ct + struct.pack("<QQ", len(ct), 0))
    if expected != tag: raise ValueError("MAC failure")
    return bytes(a^b for a,b in zip(ct, chacha20_block(key, nonce, 1)))

def load_vault(pw):
    if not VAULT.exists():
        salt = os.urandom(16)
        key = hashlib.scrypt(pw.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)
        VAULT.write_bytes(salt + encrypt(key, b'{"files":[]}'))
        print("New vault created")
        return salt, {"files":[]}, key
    data = VAULT.read_bytes()
    salt, blob = data[:16], data[16:]
    key = hashlib.scrypt(pw.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)
    pt = decrypt(key, blob)
    return salt, json.loads(pt), key

def save_vault(salt, vault_data, key):
    backup()
    encrypted = encrypt(key, json.dumps(vault_data, indent=2).encode())
    VAULT.write_bytes(salt + encrypted)
    print("Saved + backup created")

print("KAPTANOVI FILE VAULT — Nov 17 2025")
salt, vault, key = None, None, None

while True:
    print("\n1) Unlock    2) New vault    3) Quit")
    c = input("> ")
    if c == "3": break
    if c == "2":
        pw = getpass.getpass("New master password: ")
        pw2 = getpass.getpass("Confirm: ")
        if pw != pw2: print("No match"); continue
        salt, vault, key = load_vault(pw)
    if c == "1":
        pw = getpass.getpass("Master password: ")
        try:
            salt, vault, key = load_vault(pw)
            print("Vault unlocked!")
            break
        except Exception as e:
            print("Wrong or corrupted:", e)

while key:
    print(f"\nFiles stored: {len(vault['files'])} | a=add f=list v=view d=delete s=save x=lock q=quit")
    c = input("> ").lower()
    if c == "q": break
    if c == "x":
        save_vault(salt, vault, key); key = None; print("Locked"); continue
    if c == "s":
        save_vault(salt, vault, key); continue

    if c == "a":
        path = input("Path to file (e.g. /sdcard/Download/secret.jpg): ").strip()
        if not Path(path).exists():
            print("File not found")
        else:
            name = input("Save as (name inside vault): ") or Path(path).name
            data = Path(path).read_bytes()
            b64 = base64.b64encode(data).decode()
            vault["files"].append({"name": name, "data": b64})
            print(f"Added {name} ({len(data)/1024:.1f} KB)")

    if c == "f":
        for i,f in enumerate(vault["files"]):
            print(f"{i+1}) {f['name']}")

    if c == "v":
        i = int(input("File number: "))-1
        if 0 <= i < len(vault["files"]):
            name = vault["files"][i]["name"]
            data = base64.b64decode(vault["files"][i]["data"])
            out = Path(name)
            out.write_bytes(data)
            print(f"Exported → {out} ({len(data)/1024:.1f} KB)")

    if c == "d":
        i = int(input("Delete number: "))-1
        if 0 <= i < len(vault["files"]):
            del vault["files"][i]
            print("Deleted")
EOF
