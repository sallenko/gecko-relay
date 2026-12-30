# Gecko Relay for Home Assistant

A relay between an in.touch2 box and Gecko's server. It keeps the spa clock right if Gecko's server stops answering.

```
in.touch2 box  <->  Home Assistant  <->  Gecko's server  <->  the Gecko app outside your wifi
```

**Experimental.** So far it has been tested only against a simulated box and server.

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
- It listens only to the box and to Gecko's server.
- It does not send the time unless the computer's clock is confirmed to be set from the network.

The Gecko integration talks to the box directly on your own network and is not affected.

## Entities

| Entity | Shows |
|---|---|
| Spa clock last set | When the box last got the time |
| Clock set by | Gecko or Home Assistant |
| Gecko's server | If the server answers |
| in.touch2 box | If the box has been heard in the last 70 seconds |
| Own clock confirmed | If the computer's clock is set from the network |
| Connections to Gecko | Number of new connections since the start |
| Mode | *Gecko first*, or *Home Assistant only* (nothing is passed on, for testing) |

"Last set" means that the answer was sent. The box does not confirm it.

## Requirements

- Home Assistant with a fixed IP address, and UDP port 10022 free. In Docker, use host networking.
- A router where you can point one name to another address.

## Set up

1. Add this repository in HACS as an Integration, download it and restart Home Assistant.
2. Settings > Devices & services > Add integration > Gecko Relay. Enter the IP address of the box.
3. In the router, point `intouch.geckoal.com` to the IP address of Home Assistant.
4. Disconnect the power to the box for 10 seconds. It looks up the address only when it starts.

To go back, remove the name from the router and restart the box.

## Limitations

- While Home Assistant is off, the box gets no answers, and the app does not work outside your wifi.
- The weekday number for Sunday is not known. It is learned the first time Gecko's server answers on a Sunday. Until then 0 is used.
- The lamp on the box can be blue even if Gecko's server does not answer, because the relay answers instead. Look at the entity *Gecko's server*.
- The messages are not encrypted. That is how the box and Gecko's server work.

This is an unofficial project, not made by Gecko Alliance.
