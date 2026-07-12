import { createSlice, createAsyncThunk } from "@reduxjs/toolkit";
import api from "../api/client";

const initialForm = {
  interaction_type: "Meeting",
  attendees: "",
  topics_discussed: "",
  sentiment: "neutral",
  outcomes: "",
  follow_up_actions: "",
};

export const submitInteraction = createAsyncThunk(
  "interactions/submit",
  async ({ hcpId, form }) => {
    const { data } = await api.post("/interactions", {
      hcp_id: hcpId,
      ...form,
    });
    return data;
  }
);

const interactionsSlice = createSlice({
  name: "interactions",
  initialState: {
    form: initialForm,
    lastSaved: null,
    status: "idle",
    error: null,
  },
  reducers: {
    updateField(state, action) {
      const { field, value } = action.payload;
      state.form[field] = value;
    },
    resetForm(state) {
      state.form = initialForm;
      state.lastSaved = null;
    },
    // lets the chat assistant push extracted fields into the structured form
    hydrateFromAgent(state, action) {
      state.form = { ...state.form, ...action.payload };
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(submitInteraction.pending, (state) => {
        state.status = "saving";
        state.error = null;
      })
      .addCase(submitInteraction.fulfilled, (state, action) => {
        state.status = "succeeded";
        state.lastSaved = action.payload;
        state.form = initialForm;
      })
      .addCase(submitInteraction.rejected, (state, action) => {
        state.status = "failed";
        state.error = action.error.message;
      });
  },
});

export const { updateField, resetForm, hydrateFromAgent } = interactionsSlice.actions;
export default interactionsSlice.reducer;
