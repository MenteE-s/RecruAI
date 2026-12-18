import React, { useEffect, useState, useCallback } from "react";
import { useParams } from "react-router-dom";
import DashboardLayout from "../../components/layout/DashboardLayout";
import IndividualNavbar from "../../components/layout/IndividualNavbar";
import Card from "../../components/ui/Card";
import TextInterview from "../../components/interviews/TextInterview";
import { api } from "../../utils/apiClient";

export default function PracticeRoom() {
  const { sessionId } = useParams();

  const [session, setSession] = useState(null);
  const [messages, setMessages] = useState([]);
  const [isTyping, setIsTyping] = useState(false);
  const [error, setError] = useState("");

  const conversationUrl = `/api/interviews/${sessionId}/conversation`;
  const chatUrl = `/api/interviews/${sessionId}/chat`;

  const load = useCallback(async () => {
    setError("");
    try {
      const [interview, conversation] = await Promise.all([
        api.get(`/api/interviews/${sessionId}`).catch(() => null),
        api.get(conversationUrl).catch(() => null),
      ]);

      if (interview) {
        setSession(interview.interview || interview);
      } else {
        setError("Could not load the interview session.");
      }

      // Conversation may be empty for a brand-new session; that is not fatal.
      setMessages(
        conversation && Array.isArray(conversation.conversation)
          ? conversation.conversation
          : []
      );
    } catch (err) {
      setError(err.message || "Could not load the practice session.");
    }
  }, [sessionId, conversationUrl]);

  useEffect(() => {
    load();
  }, [load]);

  const handleSendMessage = useCallback(
    async (message) => {
      if (!message.trim()) return;

      const userMessage = message.trim();
      setIsTyping(true);
      setError("");

      try {
        const data = await api.post(chatUrl, { message: userMessage });

        // Refresh from the authoritative transcript so both sides stay in sync.
        const convData = await api.get(conversationUrl).catch(() => null);
        if (convData) {
          setMessages(Array.isArray(convData.conversation) ? convData.conversation : []);
        } else {
          setMessages((prev) => [
            ...prev,
            { type: "user", sender: "You", content: userMessage, created_at: new Date().toISOString() },
            { type: "agent", sender: data.agent_name || "AI Assistant", content: data.response, created_at: new Date().toISOString() },
          ]);
        }
      } catch (err) {
        setError(err.message || "AI unavailable");
        alert(err.message || "The interviewer couldn't respond. Try again.");
      } finally {
        setIsTyping(false);
      }
    },
    [chatUrl, conversationUrl]
  );

  if (error) {
    return (
      <DashboardLayout NavbarComponent={IndividualNavbar}>
        <Card>
          <p className="text-red-600">{error}</p>
          <button onClick={load} className="mt-2 text-sm text-blue-600">
            Try again
          </button>
        </Card>
      </DashboardLayout>
    );
  }

  return (
    <DashboardLayout NavbarComponent={IndividualNavbar}>
      {!session ? (
        <Card>
          <p>Loading practice session...</p>
        </Card>
      ) : (
        <TextInterview
          interviewId={session.id}
          interviewData={session}
          isInterviewer={false}
          interviewMode={"auto"}
          messages={messages}
          isTyping={isTyping}
          onSendMessage={handleSendMessage}
        />
      )}
    </DashboardLayout>
  );
}
