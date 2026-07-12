import { createSlice, createAsyncThunk } from "@reduxjs/toolkit";
import api from "../api/client";

export const sendChatMessage = createAsyncThunk(
  "chat/send",
  async ({ message, hcpId, threadId }) => {
    const { data } = await api.post("/chat", {
      message,
      hcp_id: hcpId,
      thread_id: threadId,
    });
    return { message, ...data };
  }
);

const chatSlice = createSlice({
  name: "chat",
  initialState: {
    messages: [], // { role: 'user' | 'agent', text, toolCalls }
    threadId: "session-" + Date.now(),
    status: "idle",
  },
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(sendChatMessage.pending, (state, action) => {
        state.status = "loading";
        state.messages.push({ role: "user", text: action.meta.arg.message });
      })
      .addCase(sendChatMessage.fulfilled, (state, action) => {
        state.status = "idle";
        state.messages.push({
          role: "agent",
          text: action.payload.reply,
          toolCalls: action.payload.tool_calls,
        });
      })
      .addCase(sendChatMessage.rejected, (state, action) => {
        state.status = "idle";
        state.messages.push({
          role: "agent",
          text: "Sorry, something went wrong reaching the agent: " + action.error.message,
          toolCalls: [],
        });
      });
  },
});

export default chatSlice.reducer;
