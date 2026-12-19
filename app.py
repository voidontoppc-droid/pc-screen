
from flask import Flask, render_template
from flask_socketio import SocketIO, emit
from flask import request
import string
import secrets

app = Flask(__name__)
app.config["SECRET_KEY"] = secrets.token_hex(32)

socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    async_mode="threading"
)

rooms = {}


@app.route("/")
def home():
    return render_template("index.html")


@socketio.on("join-room")
def join_room(data):
    room = str(data.get("room", "")).upper()
    role = data.get("role")

    if len(room) != 6 or role not in ("host", "viewer"):
        emit("error-message", "Invalid room or role")
        return

    if role == "host":
        if room in rooms and rooms[room].get("host"):
            emit("error-message", "Room already exists")
            return

        rooms[room] = {"host": request.sid, "viewer": None}

    else:
        if room not in rooms or not rooms[room].get("host"):
            emit("error-message", "Room not found")
            return

        if rooms[room].get("viewer"):
            emit("error-message", "Room is full")
            return

        rooms[room]["viewer"] = request.sid

    from flask_socketio import join_room as join
    join(room)

    emit("joined", {"room": room, "role": role})

    if role == "viewer":
        socketio.emit(
            "viewer-joined",
            room=room,
            to=rooms[room]["host"]
        )


@socketio.on("offer")
def handle_offer(data):
    room = str(data.get("room", "")).upper()
    if room in rooms and rooms[room].get("host") == request.sid:
        target = rooms[room].get("viewer")
        if target:
            socketio.emit("offer", data, to=target)


@socketio.on("answer")
def handle_answer(data):
    room = str(data.get("room", "")).upper()
    if room in rooms and rooms[room].get("viewer") == request.sid:
        target = rooms[room].get("host")
        if target:
            socketio.emit("answer", data, to=target)


@socketio.on("ice-candidate")
def handle_ice(data):
    room = str(data.get("room", "")).upper()

    if room not in rooms:
        return

    current = rooms[room]
    if request.sid == current.get("host"):
        target = current.get("viewer")
    elif request.sid == current.get("viewer"):
        target = current.get("host")
    else:
        return

    if target:
        socketio.emit("ice-candidate", data, to=target)


@socketio.on("disconnect")
def handle_disconnect():
    for room, members in list(rooms.items()):
        if members.get("host") == request.sid:
            socketio.emit("peer-left", room=room)
            del rooms[room]
            break

        if members.get("viewer") == request.sid:
            members["viewer"] = None
            socketio.emit(
                "peer-left",
                room=room,
                to=members["host"]
            )
            break


if __name__ == "__main__":
    socketio.run(
        app,
        host="0.0.0.0",
        port=5000,
        debug=False
    )
