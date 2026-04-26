export default function AiLoader() {
  return (
    <div className="flex items-center justify-center p-10">
      <div className="relative grid place-items-center">
        <div
          className="h-56 w-56 rounded-full will-change-transform animate-spin"
          style={{
            boxShadow:
              "0 10px 20px 0 #fff inset, 0 20px 30px 0 #ad5fff inset, 0 60px 60px 0 #471eec inset",
          }}
        />
        <div className="pointer-events-none absolute inset-0 grid place-items-center">
          <div className="h-56 w-56 rounded-full blur-2xl opacity-40 animate-pulse"
            style={{
              background:
                "radial-gradient(circle at 30% 30%, rgba(255,255,255,0.35), rgba(173,95,255,0.20) 40%, rgba(71,30,236,0.10) 70%, rgba(0,0,0,0) 100%)",
            }}
          />
        </div>
        <div className="pointer-events-none absolute inset-0 grid place-items-center">
          <span className="text-lg font-medium text-white/70 animate-pulse">
            Generating
          </span>
        </div>
      </div>
    </div>
  );
}
