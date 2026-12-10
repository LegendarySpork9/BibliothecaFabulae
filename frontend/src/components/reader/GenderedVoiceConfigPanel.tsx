import { VoiceSelector } from "./VoiceSelector";

interface GenderedVoiceConfigPanelProps {
  narratorVoice: string;
  maleVoice: string;
  femaleVoice: string;
  onNarratorChange: (voice: string) => void;
  onMaleChange: (voice: string) => void;
  onFemaleChange: (voice: string) => void;
}

export function GenderedVoiceConfigPanel({
  narratorVoice,
  maleVoice,
  femaleVoice,
  onNarratorChange,
  onMaleChange,
  onFemaleChange,
}: GenderedVoiceConfigPanelProps) {
  return (
    <div className="space-y-3 w-full">
      <div>
        <label className="block text-xs font-medium text-gray-400 mb-1">
          Narrator voice
        </label>
        <VoiceSelector
          value={narratorVoice}
          onChange={onNarratorChange}
          compact
        />
      </div>

      <div>
        <label className="block text-xs font-medium text-gray-400 mb-1">
          Male dialogue voice
        </label>
        <VoiceSelector
          value={maleVoice}
          onChange={onMaleChange}
          compact
        />
      </div>

      <div>
        <label className="block text-xs font-medium text-gray-400 mb-1">
          Female dialogue voice
        </label>
        <VoiceSelector
          value={femaleVoice}
          onChange={onFemaleChange}
          compact
        />
      </div>
    </div>
  );
}
