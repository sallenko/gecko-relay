# Gecko Relay for Home Assistant

A relay between an in.touch2 box and Gecko's server. It keeps the spa clock right if Gecko's server stops answering.

```
in.touch2 box  <->  Home Assistant  <->  Gecko's server  <->  the Gecko app outside your wifi
```

**Experimental.** Tested briefly on one real box with version 0.1.1: the box accepted the relay, and the clock was set through it. The app outside the wifi has not been tested, and later versions have been tested only against a simulated box and server.

> **The relay needs an IP address of its own.** If it shares the address of Home Assistant, the Gecko integration loses the spa. That happened with version 0.1.1. The box most likely takes Home Assistant for Gecko's server and sends its answers to the relay. Since version 0.2.0 the relay refuses to start with a shared address.
>
> **Do not use a version before 0.2.1.** They could register the spa with Gecko even if the box did not use the relay. The app then stops working outside the wifi until the box is restarted.

## What it does

- Passes everything between the box and Gecko's server, unchanged and at once.
- If Gecko's server does not answer within 3 seconds, it answers the three messages below itself.
- After three missed answers it tries a new connection. Some connections to Gecko's server are never answered.
- Remembers the box's hello message, so that the box can be registered again after a restart. It is sent only while the box uses the relay.
- Checks every 20 seconds that Gecko's server answers, also while no box is connected.

| Message from the box | Seen how often | Answer |
|---|---|---|
| Hello | when the box starts | confirmation |
| Sign of life | every 20 seconds | confirmation |
| What time is it? | about every 12 hours | local date, weekday and time |

Everything else, such as traffic from the app, needs Gecko's server.

## What it does not do

- It never changes the contents of a message, and it cannot create a command to the spa.
- It never stores commands or sends them again. A command that cannot be delivered at once is dropped.
- It does not log or show the contents.
- It listens only on its own address, and only to the box and to Gecko's server.
- It does not send the time unless the computer's clock is confirmed to be set from the network.

The Gecko integration still talks to the box directly on your own network. The relay is not part of that.

## Entities

| Entity | Shows |
|---|---|
| Spa clock last set | When the box last got the time |
| Clock set by | Gecko or Home Assistant |
| Gecko's server | If the server answers |
| in.touch2 box | If the box uses the relay: it has said hello, or asked something at least twice, and been heard in the last 70 seconds |
| Own clock confirmed | If the computer's clock is set from the network |
| Connections to Gecko | Number of new connections since the start |
| Mode | *Gecko first*, or *Home Assistant only* (nothing is passed on, for testing) |

"Last set" means that the answer was sent. The box does not confirm it.

## Requirements

- An extra IP address on the computer that runs Home Assistant, used only by the relay. It must be free, and your router must not give it to another device.
- UDP port 10022 free on that address. In Docker, use host networking.
- A router where you can point one name to another address.

## Set up

1. Add the extra address to the computer. For a test on Linux, with your own address and network interface:

   ```
   sudo ip addr add 192.168.0.62/32 dev eth0
   ```

   Use `/32`, so that Home Assistant keeps using its normal address. The address is gone after a restart of the computer. To keep it, add it in the network settings of the computer.
2. Add this repository in HACS as an Integration, download it and restart Home Assistant.
3. Settings > Devices & services > Add integration > Gecko Relay. Enter the IP address of the box and the relay's own address.
4. Check that the entity *Gecko's server* is on.
5. In the router, point `intouch.geckoal.com` to the relay's own address.
6. Disconnect the power to the box for 10 seconds. It looks up the address only when it starts.
7. Check that the entity *in.touch2 box* is on, and that the Gecko integration connects to the spa again within 3 minutes.

To go back, restore the name in the router and restart the box.

**Updating from 0.1:** add the extra address, then select Reconfigure for the integration.

## Limitations

- While Home Assistant is off, the box gets no answers, and the app does not work outside your wifi.
- The weekday number for Sunday is not known. It is learned the first time Gecko's server answers on a Sunday. Until then 0 is used.
- The lamp on the box can be blue even if Gecko's server does not answer, because the relay answers instead. Look at the entity *Gecko's server*.
- The messages are not encrypted. That is how the box and Gecko's server work.

This is an unofficial project, not made by Gecko Alliance.
