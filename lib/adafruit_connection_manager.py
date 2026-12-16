






















__version__ = "3.1.8"
__repo__ = "https://github.com/adafruit/Adafruit_CircuitPython_ConnectionManager.git"

import errno
import sys

WIZNET5K_SSL_SUPPORT_VERSION = (9, 1)

if not sys.implementation.name == "circuitpython":
 from typing import List, Optional, Tuple

 from circuitpython_typing.socket import (
CircuitPythonSocketType,
InterfaceType,
SocketpoolModuleType,
SocketType,
SSLContextType,
)


class _FakeSSLSocket:
 def __init__(self, socket: CircuitPythonSocketType, tls_mode: int) -> None:
  self._socket = socket
  self._mode = tls_mode
  self.settimeout = socket.settimeout
  self.send = socket.send
  self.recv = socket.recv
  self.close = socket.close
  self.recv_into = socket.recv_into


  self._interface = getattr(socket, "_interface", None)
  self._socket_pool = getattr(socket, "_socket_pool", None)

 def connect(self, address: Tuple[str, int]) -> None:

  try:
   return self._socket.connect(address, self._mode)
  except RuntimeError as error:
   raise OSError(errno.ENOMEM, str(error)) from error


class _FakeSSLContext:
 def __init__(self, iface: InterfaceType) -> None:
  self._iface = iface

 def wrap_socket(
self, socket: CircuitPythonSocketType, server_hostname: Optional[str] = None
) -> _FakeSSLSocket:

  if hasattr(self._iface, "TLS_MODE"):
   return _FakeSSLSocket(socket, self._iface.TLS_MODE)

  raise ValueError("This radio does not support TLS/HTTPS")


def create_fake_ssl_context(
socket_pool: SocketpoolModuleType, iface: InterfaceType
) -> _FakeSSLContext:










 if hasattr(socket_pool, "set_interface"):

  socket_pool.set_interface(iface)

 return _FakeSSLContext(iface)


class CPythonNetwork:
 """Radio object to use when using ConnectionManager in CPython."""


_global_connection_managers = {}
_global_key_by_socketpool = {}
_global_socketpools = {}
_global_ssl_contexts = {}


def _get_radio_hash_key(radio):
 try:
  return hash(radio)
 except TypeError:
  return radio.__class__.__name__


def get_radio_socketpool(radio):








 key = _get_radio_hash_key(radio)
 if key not in _global_socketpools:
  class_name = radio.__class__.__name__
  if class_name == "Radio":
   import ssl

   import socketpool

   pool = socketpool.SocketPool(radio)
   ssl_context = ssl.create_default_context()

  elif class_name == "ESP_SPIcontrol":
   import adafruit_esp32spi.adafruit_esp32spi_socketpool as socketpool

   pool = socketpool.SocketPool(radio)
   ssl_context = create_fake_ssl_context(pool, radio)

  elif class_name == "WIZNET5K":
   import adafruit_wiznet5k.adafruit_wiznet5k_socketpool as socketpool

   pool = socketpool.SocketPool(radio)




   ssl_context = None
   implementation_name = sys.implementation.name
   implementation_version = sys.implementation.version
   if (
pool.SOCK_STREAM == 1
and implementation_name == "circuitpython"
and implementation_version >= WIZNET5K_SSL_SUPPORT_VERSION
):
    try:
     import ssl

     ssl_context = ssl.create_default_context()
    except ImportError:

     pass

   if ssl_context is None:
    ssl_context = create_fake_ssl_context(pool, radio)

  elif class_name == "CPythonNetwork":
   import socket as pool
   import ssl

   ssl_context = ssl.create_default_context()

  else:
   raise ValueError(f"Unsupported radio class: {class_name}")

  _global_key_by_socketpool[pool] = key
  _global_socketpools[key] = pool
  _global_ssl_contexts[key] = ssl_context

 return _global_socketpools[key]


def get_radio_ssl_context(radio):








 get_radio_socketpool(radio)
 return _global_ssl_contexts[_get_radio_hash_key(radio)]


class ConnectionManager:


 def __init__(
self,
socket_pool: SocketpoolModuleType,
) -> None:
  self._socket_pool = socket_pool

  self._available_sockets = set()
  self._key_by_managed_socket = {}
  self._managed_socket_by_key = {}

 def _free_sockets(self, force: bool = False) -> None:

  available_sockets = list(self._available_sockets)
  for socket in available_sockets:
   self.close_socket(socket)
  if force:
   open_sockets = list(self._managed_socket_by_key.values())
   for socket in open_sockets:
    self.close_socket(socket)

 def _register_connected_socket(self, key, socket):

  self._key_by_managed_socket[socket] = key
  self._managed_socket_by_key[key] = socket

 def _get_connected_socket(
self,
addr_info: List[Tuple[int, int, int, str, Tuple[str, int]]],
host: str,
port: int,
timeout: float,
is_ssl: bool,
ssl_context: Optional[SSLContextType] = None,
):
  socket = self._socket_pool.socket(addr_info[0], addr_info[1])

  if is_ssl:
   socket = ssl_context.wrap_socket(socket, server_hostname=host)
   connect_host = host
  else:
   connect_host = addr_info[-1][0]


  socket.settimeout(timeout)

  try:
   socket.connect((connect_host, port))
  except (MemoryError, OSError):

   socket.close()
   raise

  return socket

 @property
 def available_socket_count(self) -> int:

  return len(self._available_sockets)

 @property
 def managed_socket_count(self) -> int:

  return len(self._managed_socket_by_key)

 def close_socket(self, socket: SocketType) -> None:





  if socket not in self._managed_socket_by_key.values():
   raise RuntimeError("Socket not managed")
  socket.close()
  key = self._key_by_managed_socket.pop(socket)
  del self._managed_socket_by_key[key]
  if socket in self._available_sockets:
   self._available_sockets.remove(socket)

 def free_socket(self, socket: SocketType) -> None:

  if socket not in self._managed_socket_by_key.values():
   raise RuntimeError("Socket not managed")
  self._available_sockets.add(socket)

 def get_socket(
self,
host: str,
port: int,
proto: str,
session_id: Optional[str] = None,
*,
timeout: float = 1.0,
is_ssl: bool = False,
ssl_context: Optional[SSLContextType] = None,
) -> CircuitPythonSocketType:













  if session_id:
   session_id = str(session_id)
  key = (host, port, proto, session_id)


  if key in self._managed_socket_by_key:
   socket = self._managed_socket_by_key[key]
   if socket in self._available_sockets:
    self._available_sockets.remove(socket)
    return socket

   raise RuntimeError(f"An existing socket is already connected to {proto}//{host}:{port}")

  if proto == "https:":
   is_ssl = True
  if is_ssl and not ssl_context:
   raise ValueError("ssl_context must be provided if using ssl")

  addr_info = self._socket_pool.getaddrinfo(host, port, 0, self._socket_pool.SOCK_STREAM)[0]

  try:
   socket = self._get_connected_socket(addr_info, host, port, timeout, is_ssl, ssl_context)
   self._register_connected_socket(key, socket)
   return socket
  except (MemoryError, OSError, RuntimeError):


   if self.available_socket_count:
    self._free_sockets()
    socket = self._get_connected_socket(
addr_info, host, port, timeout, is_ssl, ssl_context
)
    self._register_connected_socket(key, socket)
    return socket

   raise


def connection_manager_close_all(
socket_pool: Optional[SocketpoolModuleType] = None, release_references: bool = False
) -> None:








 if socket_pool:
  socket_pools = [socket_pool]
 else:
  socket_pools = _global_connection_managers.keys()

 for pool in socket_pools:
  connection_manager = _global_connection_managers.get(pool, None)
  if connection_manager is None:
   raise RuntimeError("SocketPool not managed")

  connection_manager._free_sockets(force=True)

  if not release_references:
   continue

  key = _global_key_by_socketpool.pop(pool)
  if key:
   _global_socketpools.pop(key, None)
   _global_ssl_contexts.pop(key, None)

  _global_connection_managers.pop(pool, None)


def get_connection_manager(socket_pool: SocketpoolModuleType) -> ConnectionManager:



 if socket_pool not in _global_connection_managers:
  _global_connection_managers[socket_pool] = ConnectionManager(socket_pool)
 return _global_connection_managers[socket_pool]
