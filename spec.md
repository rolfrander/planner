# high-level functional specification

System for finding available dates for a meetup. The purpose of the system is for a group of people to agree on possible dates for a meeting within an interval of calendar dates.

- we only need to find a date, not a time
- there will be no authentication, the risk is low
- each user will enter a name and select dates, for each date there are three possible options: not available (red), maybe (orange), and yes (green)
- there is no need for persistent storage, the votes for dates will be collected in real time and displayed to all participants continously

## Basic datamodel:

- a session is linked to a client through a session cookie and local storage
- the session contains a name (provided by the user)
- the session also has a list of dates (the next 6 weeks) with availability as provided by the user

## synchronization protocol

two modes of operation:

- complete sync: the client saves it's entire session state in a single server call or downloads all state from the server
- incremental sync: each individual change (change of name or change of availability on a specific data) is sent to the server and distributed to all clients. Each client updates local state based on this. Each update sent from the server has a sequence number to allow the client to recognize missing updates.


## backend

- keep the full datamodel of all participants in memory
- use web-socket to communicate with each participant
- implement the server side of the basic protocol

## frontend

- show the user the next 6 weeks in a calendar view showing both the current user availability and the number of users that have answered maybe or green for each date
- let all cells be not available (red) but let the user click through orange, green, and back to red
- each change is relayed back to the server in real time
- only update the view on messages from the server to make sure that client and server are in sync
- each message from the server leads to an update of the local model and view
- if the client discovers that it is missing an incremental update, reload with a complete sync

