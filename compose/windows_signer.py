"""A Windows file's own Authenticode signer, read in Python, and the release's approval of it.

The bootstrap approves a Python file with Get-FileSigner and Assert-Publisher
(packages/windows/script-install.ps1) before it runs anything. After installation, a bound
external Python whose file changed in place (an IT update) is re-approved here, inside the
bound Python, so no PowerShell runs after installation (D-20261201-edd752). This is the
second reader of one rule. The Windows smoke holds both readers to the same verdict on real
files, and Windows only, because the reader is the operating system's.

The signer is read from the file's own signature only: Windows may answer for a file from
an installed catalog that another machine does not have (2026-11-30). The status is
WinVerifyTrust's, which, like Get-AuthenticodeSignature's, may come from such a catalog
(kernel32.dll reads Valid with no signer of its own); approval needs both, as in the
bootstrap. Nothing here retrieves anything over the network: revocation is not checked
and chain building uses what Windows has cached.
"""
from __future__ import annotations

import ctypes
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Signer:
    status: str                      # WinVerifyTrust's verdict: Valid, NotSigned, HashMismatch, ...
    thumbprint: str | None = None    # SHA-1 of the signing certificate, upper-case hex
    subject: str | None = None
    root: str | None = None          # thumbprint of the self-signed root the chain reaches
    usages: tuple[str, ...] = ()     # the signing certificate's enhanced key usages


# WinVerifyTrust results, named as Get-AuthenticodeSignature names them.
STATUS = {0: "Valid", 0x800B0100: "NotSigned", 0x800B0003: "NotSigned", 0x80096010: "HashMismatch",
          0x800B0109: "NotTrusted", 0x800B010A: "NotTrusted", 0x800B0111: "NotTrusted"}


def approves(signer: Signer | None, policy: dict[str, Any]) -> bool:
    """Assert-Publisher's rule: a valid signature, and a pinned certificate or a pinned identity
    (a usage the root's owner issues only to that publisher, under that root)."""
    if signer is None or signer.status != "Valid" or signer.thumbprint is None:
        return False
    if signer.thumbprint.upper() in {value.upper() for value in policy["publisher_thumbprints"]}:
        return True
    return any(signer.root is not None and signer.root.upper() == identity["root"].upper()
               and identity["eku"] in signer.usages for identity in policy["publisher_identities"])


def assert_publisher(path: Path, policy: dict[str, Any], read=None) -> Signer:
    signer = (read or file_signer)(Path(path))
    if not approves(signer, policy):
        named = "no signature of its own" if signer.thumbprint is None else f"signed by {signer.subject}, {signer.thumbprint}"
        raise ValueError(f"Signature approval failed for '{path}' ({signer.status}; {named}). "
                         "Use the approved distribution or ask your administrator to approve its publisher.")
    return signer


# --- Windows CryptoAPI ------------------------------------------------------------------

DWORD, WORD = ctypes.c_uint32, ctypes.c_uint16


class _GUID(ctypes.Structure):
    _fields_ = [("Data1", DWORD), ("Data2", WORD), ("Data3", WORD), ("Data4", ctypes.c_ubyte * 8)]


class _FileInfo(ctypes.Structure):  # WINTRUST_FILE_INFO
    _fields_ = [("cbStruct", DWORD), ("pcwszFilePath", ctypes.c_wchar_p), ("hFile", ctypes.c_void_p),
                ("pgKnownSubject", ctypes.c_void_p)]


class _TrustData(ctypes.Structure):  # WINTRUST_DATA
    _fields_ = [("cbStruct", DWORD), ("pPolicyCallbackData", ctypes.c_void_p), ("pSIPClientData", ctypes.c_void_p),
                ("dwUIChoice", DWORD), ("fdwRevocationChecks", DWORD), ("dwUnionChoice", DWORD),
                ("pFile", ctypes.POINTER(_FileInfo)), ("dwStateAction", DWORD), ("hWVTStateData", ctypes.c_void_p),
                ("pwszURLReference", ctypes.c_wchar_p), ("dwProvFlags", DWORD), ("dwUIContext", DWORD),
                ("pSignatureSettings", ctypes.c_void_p)]


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]


class _Algorithm(ctypes.Structure):
    _fields_ = [("pszObjId", ctypes.c_char_p), ("Parameters", _Blob)]


class _BitBlob(ctypes.Structure):
    _fields_ = [("cbData", DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte)), ("cUnusedBits", DWORD)]


class _FileTime(ctypes.Structure):
    _fields_ = [("dwLowDateTime", DWORD), ("dwHighDateTime", DWORD)]


class _CertInfo(ctypes.Structure):  # CERT_INFO
    _fields_ = [("dwVersion", DWORD), ("SerialNumber", _Blob), ("SignatureAlgorithm", _Algorithm), ("Issuer", _Blob),
                ("NotBefore", _FileTime), ("NotAfter", _FileTime), ("Subject", _Blob),
                ("SubjectPublicKeyAlgorithm", _Algorithm), ("SubjectPublicKey", _BitBlob),
                ("IssuerUniqueId", _BitBlob), ("SubjectUniqueId", _BitBlob), ("cExtension", DWORD),
                ("rgExtension", ctypes.c_void_p)]


class _CertContext(ctypes.Structure):  # CERT_CONTEXT
    _fields_ = [("dwCertEncodingType", DWORD), ("pbCertEncoded", ctypes.POINTER(ctypes.c_ubyte)),
                ("cbCertEncoded", DWORD), ("pCertInfo", ctypes.POINTER(_CertInfo)), ("hCertStore", ctypes.c_void_p)]


class _Usage(ctypes.Structure):  # CERT_ENHKEY_USAGE
    _fields_ = [("cUsageIdentifier", DWORD), ("rgpszUsageIdentifier", ctypes.POINTER(ctypes.c_char_p))]


class _UsageMatch(ctypes.Structure):  # CERT_USAGE_MATCH
    _fields_ = [("dwType", DWORD), ("Usage", _Usage)]


class _ChainPara(ctypes.Structure):  # CERT_CHAIN_PARA; nested, so RequestedUsage is pointer-aligned
    _fields_ = [("cbSize", DWORD), ("RequestedUsage", _UsageMatch)]


class _TrustStatus(ctypes.Structure):
    _fields_ = [("dwErrorStatus", DWORD), ("dwInfoStatus", DWORD)]


class _ChainElement(ctypes.Structure):  # CERT_CHAIN_ELEMENT, the fields read here
    _fields_ = [("cbSize", DWORD), ("pCertContext", ctypes.POINTER(_CertContext)), ("TrustStatus", _TrustStatus)]


class _SimpleChain(ctypes.Structure):  # CERT_SIMPLE_CHAIN, the fields read here
    _fields_ = [("cbSize", DWORD), ("TrustStatus", _TrustStatus), ("cElement", DWORD),
                ("rgpElement", ctypes.POINTER(ctypes.POINTER(_ChainElement)))]


class _ChainContext(ctypes.Structure):  # CERT_CHAIN_CONTEXT, the fields read here
    _fields_ = [("cbSize", DWORD), ("TrustStatus", _TrustStatus), ("cChain", DWORD),
                ("rgpChain", ctypes.POINTER(ctypes.POINTER(_SimpleChain)))]


_GENERIC_VERIFY_V2 = (0x00AAC56B, 0xCD44, 0x11D0, (0x8C, 0xC2, 0x00, 0xC0, 0x4F, 0xC2, 0x95, 0xEE))
_ENCODING = 0x00000001 | 0x00010000           # X509_ASN_ENCODING | PKCS_7_ASN_ENCODING
_CERT_QUERY_OBJECT_FILE = 1
_CERT_QUERY_CONTENT_FLAG_PKCS7_SIGNED_EMBED = 1 << 10
_CERT_QUERY_FORMAT_FLAG_BINARY = 1 << 1
_CMSG_SIGNER_CERT_INFO_PARAM = 7
_CERT_FIND_SUBJECT_CERT = 11 << 16
_CERT_SHA1_HASH_PROP_ID = 3
_CERT_NAME_SIMPLE_DISPLAY_TYPE = 4
_CERT_FIND_EXT_ONLY_ENHKEY_USAGE_FLAG = 0x2
_CERT_CHAIN_CACHE_ONLY_URL_RETRIEVAL = 0x4
_WTD_UI_NONE, _WTD_REVOKE_NONE, _WTD_CHOICE_FILE = 2, 0, 1
_WTD_STATEACTION_VERIFY, _WTD_STATEACTION_CLOSE = 1, 2
_WTD_REVOCATION_CHECK_NONE, _WTD_CACHE_ONLY_URL_RETRIEVAL = 0x10, 0x1000


def _api():
    wintrust = ctypes.WinDLL("wintrust")
    crypt32 = ctypes.WinDLL("crypt32")
    p, u, b = ctypes.c_void_p, ctypes.POINTER(DWORD), ctypes.c_int
    certificate = ctypes.POINTER(_CertContext)
    wintrust.WinVerifyTrust.argtypes, wintrust.WinVerifyTrust.restype = [p, ctypes.POINTER(_GUID), p], ctypes.c_long
    crypt32.CryptQueryObject.argtypes = [DWORD, ctypes.c_wchar_p, DWORD, DWORD, DWORD, u, u, u,
                                         ctypes.POINTER(p), ctypes.POINTER(p), p]
    crypt32.CryptQueryObject.restype = b
    crypt32.CryptMsgGetParam.argtypes, crypt32.CryptMsgGetParam.restype = [p, DWORD, DWORD, p, u], b
    crypt32.CertFindCertificateInStore.argtypes = [p, DWORD, DWORD, DWORD, p, certificate]
    crypt32.CertFindCertificateInStore.restype = certificate
    crypt32.CertGetCertificateContextProperty.argtypes = [certificate, DWORD, p, u]
    crypt32.CertGetCertificateContextProperty.restype = b
    crypt32.CertGetNameStringW.argtypes = [certificate, DWORD, DWORD, p, ctypes.c_wchar_p, DWORD]
    crypt32.CertGetNameStringW.restype = DWORD
    crypt32.CertGetEnhancedKeyUsage.argtypes, crypt32.CertGetEnhancedKeyUsage.restype = [certificate, DWORD, p, u], b
    crypt32.CertGetCertificateChain.argtypes = [p, certificate, p, p, ctypes.POINTER(_ChainPara), DWORD, p,
                                                ctypes.POINTER(ctypes.POINTER(_ChainContext))]
    crypt32.CertGetCertificateChain.restype = b
    crypt32.CertFreeCertificateChain.argtypes = [ctypes.POINTER(_ChainContext)]
    crypt32.CertFreeCertificateContext.argtypes = [certificate]
    crypt32.CertCloseStore.argtypes = [p, DWORD]
    crypt32.CryptMsgClose.argtypes = [p]
    return wintrust, crypt32


def _status(wintrust, path: Path) -> str:
    """WinVerifyTrust's verdict on the file, without the network."""
    info = _FileInfo(ctypes.sizeof(_FileInfo), str(path), None, None)
    data = _TrustData(cbStruct=ctypes.sizeof(_TrustData), dwUIChoice=_WTD_UI_NONE,
                      fdwRevocationChecks=_WTD_REVOKE_NONE, dwUnionChoice=_WTD_CHOICE_FILE,
                      pFile=ctypes.pointer(info), dwStateAction=_WTD_STATEACTION_VERIFY,
                      dwProvFlags=_WTD_REVOCATION_CHECK_NONE | _WTD_CACHE_ONLY_URL_RETRIEVAL)
    first, second, third, fourth = _GENERIC_VERIFY_V2
    action = _GUID(first, second, third, (ctypes.c_ubyte * 8)(*fourth))
    code = wintrust.WinVerifyTrust(None, ctypes.byref(action), ctypes.byref(data)) & 0xFFFFFFFF
    data.dwStateAction = _WTD_STATEACTION_CLOSE
    wintrust.WinVerifyTrust(None, ctypes.byref(action), ctypes.byref(data))
    return STATUS.get(code, f"UnknownError 0x{code:08X}")


def _thumbprint(crypt32, certificate) -> str:
    size = DWORD(20)
    buffer = (ctypes.c_ubyte * 20)()
    if not crypt32.CertGetCertificateContextProperty(certificate, _CERT_SHA1_HASH_PROP_ID, buffer, ctypes.byref(size)):
        raise OSError("cannot read a certificate thumbprint")
    return bytes(buffer[:size.value]).hex().upper()


def _usages(crypt32, certificate) -> tuple[str, ...]:
    size = DWORD(0)
    if not crypt32.CertGetEnhancedKeyUsage(certificate, _CERT_FIND_EXT_ONLY_ENHKEY_USAGE_FLAG, None, ctypes.byref(size)):
        return ()
    buffer = ctypes.create_string_buffer(size.value)
    if not crypt32.CertGetEnhancedKeyUsage(certificate, _CERT_FIND_EXT_ONLY_ENHKEY_USAGE_FLAG, buffer, ctypes.byref(size)):
        return ()
    usage = ctypes.cast(buffer, ctypes.POINTER(_Usage)).contents
    return tuple(usage.rgpszUsageIdentifier[index].decode("ascii") for index in range(usage.cUsageIdentifier))


def _root(crypt32, certificate, store) -> str | None:
    """The self-signed root the signer descends from, with the file's embedded certificates."""
    para = _ChainPara(cbSize=ctypes.sizeof(_ChainPara))
    chain = ctypes.POINTER(_ChainContext)()
    if not crypt32.CertGetCertificateChain(None, certificate, None, store, ctypes.byref(para),
                                           _CERT_CHAIN_CACHE_ONLY_URL_RETRIEVAL, None, ctypes.byref(chain)):
        return None
    try:
        if not chain.contents.cChain:
            return None
        simple = chain.contents.rgpChain[0].contents
        if simple.cElement < 2:
            return None
        top = simple.rgpElement[simple.cElement - 1].contents.pCertContext
        info = top.contents.pCertInfo.contents
        subject = ctypes.string_at(info.Subject.pbData, info.Subject.cbData)
        issuer = ctypes.string_at(info.Issuer.pbData, info.Issuer.cbData)
        return _thumbprint(crypt32, top) if subject == issuer else None
    finally:
        crypt32.CertFreeCertificateChain(chain)


def file_signer(path: Path) -> Signer:
    """What Get-FileSigner reads, and the status of the file's own signature."""
    wintrust, crypt32 = _api()
    status = _status(wintrust, Path(path))
    encoding, content, form = DWORD(), DWORD(), DWORD()
    store, message = ctypes.c_void_p(), ctypes.c_void_p()
    if not crypt32.CryptQueryObject(_CERT_QUERY_OBJECT_FILE, str(path), _CERT_QUERY_CONTENT_FLAG_PKCS7_SIGNED_EMBED,
                                    _CERT_QUERY_FORMAT_FLAG_BINARY, 0, ctypes.byref(encoding), ctypes.byref(content),
                                    ctypes.byref(form), ctypes.byref(store), ctypes.byref(message), None):
        return Signer(status)
    certificate = None
    try:
        size = DWORD(0)
        if not crypt32.CryptMsgGetParam(message, _CMSG_SIGNER_CERT_INFO_PARAM, 0, None, ctypes.byref(size)):
            return Signer(status)
        info = ctypes.create_string_buffer(size.value)
        if not crypt32.CryptMsgGetParam(message, _CMSG_SIGNER_CERT_INFO_PARAM, 0, info, ctypes.byref(size)):
            return Signer(status)
        certificate = crypt32.CertFindCertificateInStore(store, _ENCODING, 0, _CERT_FIND_SUBJECT_CERT, info, None)
        if not certificate:
            return Signer(status)
        name = ctypes.create_unicode_buffer(512)
        crypt32.CertGetNameStringW(certificate, _CERT_NAME_SIMPLE_DISPLAY_TYPE, 0, None, name, 512)
        return Signer(status, _thumbprint(crypt32, certificate), name.value or None,
                      _root(crypt32, certificate, store), _usages(crypt32, certificate))
    finally:
        if certificate:
            crypt32.CertFreeCertificateContext(certificate)
        crypt32.CertCloseStore(store, 0)
        crypt32.CryptMsgClose(message)
