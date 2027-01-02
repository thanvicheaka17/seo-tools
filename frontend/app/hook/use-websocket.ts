import { useEffect, useRef, useState } from "react";

export function useWebSocket(url: string) {
    const [messages, setMessages] = useState<string[]>([]);
    const [connected, setConnected] = useState(false);
    const socketRef = useRef<WebSocket | null>(null);

    useEffect(() => {
        const socket = new WebSocket(url);
        socketRef.current = socket;

        socket.onopen = () => {
            setConnected(true);
        };

        socket.onmessage = (event) => {
            setMessages((prev) => [...prev, event.data]);
        };

        socket.onclose = () => {
            setConnected(false);
        };

        return () => {
            socket.close();
            socketRef.current = null;
        };
    }, [url]);

    const sendMessage = (message: string) => {
        if (socketRef.current?.readyState === WebSocket.OPEN) {
            socketRef.current.send(message);
        }
    };

    return {
        messages,
        connected,
        sendMessage,
    };
}