# Zephyr Bluetooth LE: MTU, data length, PHY, throughput

## Sizes, three different things

- ATT MTU: the largest ATT packet; a notification carries MTU − 3 bytes. Both sides announce
  theirs and use the smaller one. The specification wants it symmetric, so set the receive
  side even when only sending.
- Data length (link layer PDU payload, up to 251): how many bytes go in one radio packet.
  An MTU larger than the data length is fragmented over several packets.
- HCI ACL buffer size: what the host hands to the controller in one piece.

## Kconfig for an ATT MTU of x

- `CONFIG_BT_L2CAP_TX_MTU` ≥ x: what the MTU exchange announces for sending.
- `CONFIG_BT_BUF_ACL_RX_SIZE` ≥ x + 4 (L2CAP header); + 6 more with `CONFIG_BT_EATT`. There is
  no separate RX MTU symbol: it is derived from this one.
- `CONFIG_BT_BUF_ACL_TX_SIZE`: raise it (up to x + 4) to avoid host-side fragmentation.
- `CONFIG_BT_CTLR_DATA_LENGTH_MAX=251` for the controller's maximum PDU payload. On nRF5340
  the controller runs on the network core: set it in that image's configuration.
- Typical streaming set: TX MTU 247, ACL RX and TX 251, data length 251.
- More notifications in flight need more buffers (`CONFIG_BT_BUF_ACL_TX_COUNT`,
  `CONFIG_BT_L2CAP_TX_BUF_COUNT`, `CONFIG_BT_CONN_TX_MAX`); check the names in the
  generated `.config`, they moved between releases.

## Who starts the procedures

- By default the host starts PHY and data length updates itself (`CONFIG_BT_AUTO_PHY_UPDATE`,
  `CONFIG_BT_AUTO_DATA_LEN_UPDATE`).
- `CONFIG_BT_USER_PHY_UPDATE` and `CONFIG_BT_USER_DATA_LEN_UPDATE` let the application call
  `bt_conn_le_phy_update` and `bt_conn_le_data_len_update`; turning them on turns the
  automatic ones off, so the application must then call them, from the connected callback
  or a work item.
- MTU exchange: the client starts it with `bt_gatt_exchange_mtu`; a peripheral waits for the
  central or, when it is also client, requests it after connection.
- Read the result in the `le_phy_updated`, `le_data_len_updated` and `att_mtu_updated`
  callbacks; never assume the request was granted.
- Connection parameters: a peripheral requests a range with `bt_conn_le_param_update`
  (interval min and max, peripheral latency, supervision timeout); the central decides.
  Supervision timeout > (1 + latency) × max interval × 2.
- Phones impose their own limits (minimum interval, MTU, PHY): measure with the target phones.

## Notifications under load

- `bt_gatt_notify` and `bt_gatt_notify_cb` return 0 or a negative errno: `-ENOTCONN` when the
  link is gone, `-ENOMEM` when no buffer is free, an error when the value is too long. Size
  the value to `bt_gatt_get_mtu(conn) - 3` first.
- From the system work queue the call does not wait for buffers; from another thread it can
  wait until the host frees some, which the work queue does.
- `bt_gatt_notify_cb` with a completion callback paces the sender: send the next chunk when
  the previous one completes; the callback is skipped if the link drops first.
- Completion means handed to the controller, not received by the application on the peer:
  no-loss delivery needs an application acknowledgement.

## Connection references

- The `conn` passed to a callback is borrowed. Keep it beyond the callback only after
  `bt_conn_ref`; release with `bt_conn_unref` in `disconnected`, then set the pointer to NULL
  (recent Zephyr has `bt_conn_drop` doing both).
- Objects returned by `bt_conn_le_create` or `bt_conn_lookup_addr_le` are new references:
  unref them.
- A leaked reference keeps the connection object busy: the next connection fails with no
  free object.

## Sources

- https://docs.zephyrproject.org/latest/samples/bluetooth/mtu_update/README.html
- https://docs.zephyrproject.org/latest/doxygen/html/group__bt__gatt__server.html
- https://docs.zephyrproject.org/latest/doxygen/html/group__bt__conn.html
- https://docs.zephyrproject.org/latest/kconfig.html
- https://devzone.nordicsemi.com/guides/nrf-connect-sdk-guides/b/software/posts/building-a-bluetooth-application-on-nrf-connect-sdk-part-3-optimizing-the-connection
- https://academy.nordicsemi.com/ (Bluetooth Low Energy Fundamentals, lesson on data exchange and throughput)
