const { readFileSync } = require("node:fs");
const { io } = require("socket.io-client");

const credentials = JSON.parse(readFileSync(0, "utf8"));
const socket = io("http://127.0.0.1:3001", {
    reconnection: false,
    timeout: 5000,
});

function acknowledge(event, ...args) {
    return new Promise((resolve, reject) => {
        socket.timeout(8000).emit(event, ...args, (error, value) => {
            if (error) {
                reject(error);
            } else {
                resolve(value);
            }
        });
    });
}

socket.once("connect_error", () => {
    process.exitCode = 75;
    socket.disconnect();
});

socket.once("connect", async () => {
    try {
        const needsSetup = await acknowledge("needSetup");
        if (typeof needsSetup !== "boolean") {
            throw new Error("Unsupported setup response");
        }
        if (needsSetup) {
            const result = await acknowledge("setup", credentials.username, credentials.password);
            if (!result?.ok || await acknowledge("needSetup") !== false) {
                throw new Error("First owner setup failed");
            }
        }
        const login = await acknowledge("login", credentials);
        if (!login?.ok && login?.tokenRequired !== true) {
            throw new Error("Owner authentication failed");
        }
        console.log(needsSetup ? "owner created" : "owner verified");
    } catch (error) {
        process.exitCode = 1;
    } finally {
        socket.disconnect();
    }
});
