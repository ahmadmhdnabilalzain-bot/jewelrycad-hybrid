import { StartForm } from "@/components/StartForm";
import { offeredKinds } from "@/lib/kinds";

export const dynamic = "force-dynamic"; // the kinds on offer are a setting of the running server

export default function Home() {
  return (
    <div className="container narrow">
      <section className="hero">
        <h1>Turn one jewelry photo into a piece any gold factory can make</h1>
        <p>
          Upload a photo of a ring, bracelet, bangle, necklace, pendant or earrings you love. We design it in 3D at your
          size, show you lifelike pictures, and give you the files a factory needs.
        </p>
        <ul className="steps-strip">
          <li>One photo</li>
          <li>Your size</li>
          <li>See it from every angle</li>
          <li>Pay $20 only if you like it</li>
        </ul>
      </section>
      <StartForm kinds={offeredKinds()} />
    </div>
  );
}
